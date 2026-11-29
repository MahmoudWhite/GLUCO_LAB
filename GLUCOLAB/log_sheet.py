"""Generate a user-editable Excel meal log from explicit CareLink and Libre events.

The log mirrors the supplied 9-column spreadsheet. Patient-authored Food/Meal
info is deliberately blank. Sensor glucose near event times and +2h are
observations, not interpolated or predicted values.
"""
from __future__ import annotations

import copy
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET

import pandas as pd

NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
RN = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
PKGREL = 'http://schemas.openxmlformats.org/package/2006/relationships'
q = lambda name: '{'+NS+'}'+name

# Excel's standard gold (#FFC000) for the generated log header.
LOGO_HEADER_COLORS = ['FFFFC000','FFF8B715','FFFFD966','FFA9D18E','FF9DC3E6','FFF4B183','FFC9A7EB','FFFF9EB5']
LOGO_HEADER_COLOR = LOGO_HEADER_COLORS[0]  # default / logo gold

REASON_CATEGORIES = ['Breakfast', 'Lunch', 'Dinner', 'Snack', 'Carb entry / bolus', 'Correction bolus', 'Low glucose (sensor)', 'Other']

HEADERS = [
  'Date', 'Reason / Meal Type', 'Time', 'BG Before', 'Carbs', 'Unites',
  'BG After (2hrs)', 'Meal info', 'Notes',
]

class LogSheetProblem(ValueError):
    pass


def _num(v):
    try:
        x=float(str(v).strip().replace(',','.'))
        if pd.notna(x):return round(x,2)
    except (TypeError,ValueError):pass
    return None


def _date_scope(pump:pd.DataFrame, start:date, end:date):
    frame=pump.copy()
    cols={str(c).lower().strip():c for c in frame.columns}
    if not {'date','time'}.issubset(cols):
        raise LogSheetProblem('The pump file needs timestamped CareLink Date and Time columns.')
    combined=frame[cols['date']].fillna('').astype(str).str.strip()+' '+frame[cols['time']].fillna('').astype(str).str.strip()
    # CareLink uses year-first datetimes in exported rows.
    ts=pd.to_datetime(combined,format='%Y/%m/%d %H:%M:%S',errors='coerce')
    if ts.isna().mean()>.95:
        ts=pd.to_datetime(combined,format='mixed',errors='coerce',dayfirst=True)
    frame['__time']=ts
    return frame.loc[(ts.dt.date>=start)&(ts.dt.date<=end)&ts.notna()].sort_values('__time').reset_index(drop=True)


def _col(frame, name):
    for c in frame.columns:
        if str(c).strip().casefold()==name.casefold():return c
    return None


def _value(row, key):
    col=key.get('col')
    return row[col] if col else ''


def pump_events(pump:pd.DataFrame,start:date,end:date):
    """Only explicit BWZ carbs and delivered bolus doses; no inferred meals/doses."""
    frame=_date_scope(pump,start,end)
    fields=['BWZ Carb Input (grams)','BWZ BG Input (mg/dL)','BWZ Correction Estimate (U)',
            'BWZ Status','Bolus Volume Delivered (U)','Bolus Type','Event Marker','Bolus Number']
    co={k:_col(frame,k) for k in fields}
    wizard=[]; delivered=[]; other=[]
    for i,row in frame.iterrows():
        t=row['__time']
        carbs=_num(row[co['BWZ Carb Input (grams)']]) if co['BWZ Carb Input (grams)'] else None
        bg=_num(row[co['BWZ BG Input (mg/dL)']]) if co['BWZ BG Input (mg/dL)'] else None
        correction=_num(row[co['BWZ Correction Estimate (U)']]) if co['BWZ Correction Estimate (U)'] else None
        status=str(row[co['BWZ Status']]).strip().lower() if co['BWZ Status'] else ''
        if carbs is not None or (correction is not None and correction>0):
            wizard.append(dict(t=t,carbs=carbs,bg=bg,correction=correction,status=status,used=False))
        dose=_num(row[co['Bolus Volume Delivered (U)']]) if co['Bolus Volume Delivered (U)'] else None
        if dose is not None and dose>0:
            number=str(row[co['Bolus Number']]).strip() if co['Bolus Number'] else ''
            kind=str(row[co['Bolus Type']]).strip() if co['Bolus Type'] else ''
            delivered.append(dict(t=t,insulin=dose,number=number,kind=kind))
        marker=str(row[co['Event Marker']]).strip() if co['Event Marker'] else ''
        if marker and marker.lower() not in {'nan','-'} and any(term in marker.lower() for term in ('meal','snack','carb','exercise','activity','low','hypo')):
            other.append(dict(t=t,kind='Pump event: '+marker[:70],carbs=None,insulin=None,bg=None))
    events=[]
    # CareLink can write a selected bolus record and a delivered record. Only
    # delivered is counted. BWZ event typically precedes delivery by 4–8 min.
    for b in delivered:
        candidates=[w for w in wizard if not w['used'] and timedelta(minutes=-2)<=b['t']-w['t']<=timedelta(minutes=20)]
        w=min(candidates,key=lambda x:abs((b['t']-x['t']).total_seconds())) if candidates else None
        if w:w['used']=True
        c=w['carbs'] if w and w['carbs'] is not None and w['carbs']>0 else None
        if c is not None:category='Carb entry / bolus'
        elif w and (w['correction'] or 0)>0:category='Correction bolus'
        else:category='Bolus (type unverified)'
        events.append(dict(t=w['t'] if w else b['t'],kind=category,carbs=c,insulin=b['insulin'],
                           bg=w['bg'] if w else None))
    for w in wizard:
        if not w['used'] and w['carbs'] is not None and w['carbs']>0:
            events.append(dict(t=w['t'],kind='Carb entry (dose unverified)',carbs=w['carbs'],insulin=None,bg=w['bg']))
    events.extend(other)
    # Keep distinct events; do not sum possible dual-wave bolus parts into a fabricated dose.
    return sorted(events,key=lambda x:x['t'])


def glucose_readings(normalized_csv:bytes,start:date,end:date):
    from io import BytesIO
    frame=pd.read_csv(BytesIO(normalized_csv),low_memory=False)
    time=pd.to_datetime(frame['Device Timestamp'],errors='coerce',format='%Y/%m/%d %H:%M:%S')
    value_col=next((c for c in frame.columns if c.startswith('Historic Glucose (')),None)
    if not value_col:raise LogSheetProblem('No timestamped sensor glucose readings were found.')
    v=pd.to_numeric(frame[value_col],errors='coerce')
    df=pd.DataFrame({'t':time,'v':v}).dropna().sort_values('t')
    lo=pd.Timestamp(start)-pd.Timedelta(hours=1)
    hi=pd.Timestamp(end)+pd.Timedelta(days=1,hours=3)
    df=df[(df.t>=lo)&(df.t<=hi)]
    unit='mmol/L' if 'mmol/L' in value_col else 'mg/dL'
    return df,unit


def _nearest(readings,t,minutes=15):
    if readings.empty:return None
    ts=pd.Timestamp(t)
    delta=(readings.t-ts).abs()
    i=delta.idxmin()
    if delta.loc[i]>pd.Timedelta(minutes=minutes):return None
    return round(float(readings.loc[i,'v']),1)


def _after_two_hours(readings, t, max_extra_minutes=90, include_time=False):
    """First real sensor value at/after +2h, never a value before +2h.

    Stop after 90 additional minutes so a disconnected CGM does not make a
    much later (possibly next-day) value appear to be a post-meal check.
    """
    if readings.empty:
        return None
    target = pd.Timestamp(t) + pd.Timedelta(hours=2)
    candidates = readings.loc[
        (readings.t >= target) &
        (readings.t <= target + pd.Timedelta(minutes=max_extra_minutes))
    ]
    if candidates.empty:
        return None
    sample = candidates.iloc[0]
    value = round(float(sample.v), 1)
    return (value, pd.Timestamp(sample.t)) if include_time else value


def _low_events(readings,start,end,unit):
    """One observation per CGM low episode, not one per low sensor sample."""
    if readings.empty:return []
    # The Excel log intentionally uses <80 mg/dL; dashboard rules are unchanged.
    threshold=(80/18) if unit=='mmol/L' else 80
    r=readings[(readings.t.dt.date>=start)&(readings.t.dt.date<=end)].sort_values('t')
    events=[]; prior_low=False; prev=None
    for point in r.itertuples(index=False):
        low=point.v<threshold
        gap=prev is None or point.t-prev>pd.Timedelta(minutes=20)
        if low and (not prior_low or gap):
            events.append(dict(t=point.t,kind='Low glucose (sensor)',carbs=None,insulin=None,bg=round(float(point.v),1)))
        prior_low=low;prev=point.t
    return events


def _day_label(day):
    wd={'Mon':'Mon','Tue':'Tues','Wed':'Wed','Thu':'Thurs','Fri':'Fri','Sat':'Sat','Sun':'Sun'}[day.strftime('%a')]
    return f"{wd} {day.strftime('%b')}. {day.day}"

def build_rows(pump,normalized_glucose,start,end,include_after_times=False):
    readings,unit=glucose_readings(normalized_glucose,start,end)
    events=pump_events(pump,start,end)+_low_events(readings,start,end,unit)
    events.sort(key=lambda e:e['t'])
    grouped={}
    for ev in events:grouped.setdefault(ev['t'].date(),[]).append(ev)
    rows=[]
    after_times=[]
    day=start
    while day<=end:
        current=grouped.get(day,[])
        if not current:
            rows.append([_day_label(day),None,None,None,None,None,None,None,None])
            after_times.append(None)
            day+=timedelta(days=1)
            continue
        for i,ev in enumerate(current):
            t=ev['t']
            bg=ev['bg'] if ev['bg'] is not None else _nearest(readings,t)
            # Never use a pre-two-hour value; next observed reading within 90m.
            after_sample=_after_two_hours(readings,t,include_time=True)
            after=after_sample[0] if after_sample else None
            after_times.append(after_sample[1] if after_sample else None)
            rows.append([_day_label(day) if i==0 else None,
                         ev['kind'],(t.hour*3600+t.minute*60+t.second)/86400,
                         bg, f"{ev['carbs']:g} g" if ev['carbs'] is not None else None,
                         ev['insulin'],after,None,None])
        day+=timedelta(days=1)
    return (rows,unit,after_times) if include_after_times else (rows,unit)


def _replace_cell(cell,val):
    cell.attrib.pop('t',None)
    for child in list(cell):cell.remove(child)
    if val is None:return
    if isinstance(val,str):
        cell.set('t','inlineStr')
        is_=ET.SubElement(cell,q('is'))
        t=ET.SubElement(is_,q('t'))
        if val.startswith(' ') or val.endswith(' '):t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
        t.text=val
    else:
        ET.SubElement(cell,q('v')).text=format(float(val),'.13g')


def generate_xlsx(rows:list[list],template_path:Path,after_times=None):
    """Recreate the supplied styled sheet from the formatting-only XLSX template.

    The workbook is written with openpyxl (valid by construction for Excel).
    Only *style* comes from the template; no historical food descriptions,
    comments, hidden cells or readings are carried over.
    """
    from copy import copy
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    # Use the template file when present; otherwise the identical copy embedded in log_template_data.py,
    # so the export still works if the assets folder was not uploaded to the server.
    if template_path and Path(template_path).is_file():
        wb=load_workbook(template_path)
    else:
        import base64
        from log_template_data import TEMPLATE_B64
        wb=load_workbook(BytesIO(base64.b64decode(TEMPLATE_B64)))
    ws=wb.active
    last_col=len(HEADERS)  # 9: A..I
    def snapshot(row):
        styles=[copy(ws.cell(row,c)._style) for c in range(1,9)]
        styles.append(copy(styles[-1]))   # Notes column copies Meal info style
        return styles
    proto_header=snapshot(1)
    proto_begin=snapshot(2)
    proto_middle=snapshot(3)
    proto_end=snapshot(8)
    # The template's last-row BG After cell is unstyled (small, no border); reuse the Carbs/Units cell style.
    proto_end[6]=copy(proto_end[5])
    for rng in list(ws.merged_cells.ranges):ws.unmerge_cells(str(rng))
    ws.delete_rows(2,max(ws.max_row,60))
    ws.data_validations.dataValidation=[]
    import random
    gold=PatternFill('solid',fgColor=random.choice(LOGO_HEADER_COLORS))
    for c,title in enumerate(HEADERS,start=1):
        cell=ws.cell(1,c,title)
        cell._style=copy(proto_header[c-1])
        cell.fill=gold
    ws.row_dimensions[1].height=56.25
    # Rows belonging to one date are merged in column A.
    blocks=[];start_idx=None
    for idx,values in enumerate(rows):
        if values[0] is not None:
            if start_idx is not None:blocks.append((start_idx,idx-1))
            start_idx=idx
    if start_idx is not None:blocks.append((start_idx,len(rows)-1))
    short={first+2 for first,last in blocks if last-first<6}
    for idx,values in enumerate(rows):
        n=idx+2
        is_new=values[0] is not None
        next_new=idx==len(rows)-1 or rows[idx+1][0] is not None
        proto=proto_end if next_new else proto_begin if is_new else proto_middle
        for c in range(1,last_col+1):
            v=values[c-1] if c-1<len(values) else None
            cell=ws.cell(n,c,v)
            cell._style=copy(proto[c-1])
            if c==7:cell.number_format='General'
        ws.row_dimensions[n].height=18.75
    for first,last in blocks:
        if last>first:ws.merge_cells(start_row=first+2,start_column=1,end_row=last+2,end_column=1)
    # Dates are rotated like the hand-made sheet; give short days enough
    # height (about 80pt in total) so the rotated text is never cut off.
    for first,last in blocks:
        count=last-first+1
        if count*18.75<80:
            h=80/count
            for r in range(first+2,last+3):ws.row_dimensions[r].height=h
    ws.column_dimensions['I'].width=24.7109375
    # Dropdown for Reason / Meal Type, including blank rows for future edits.
    dv=DataValidation(type='list',formula1='"'+','.join(REASON_CATEGORIES)+'"',allow_blank=True,
                      showInputMessage=True,showErrorMessage=True,errorStyle='stop',
                      promptTitle='Reason / Meal Type',prompt='Select a meal or recorded event category.',
                      errorTitle='Choose a category',error='Please choose a value from the dropdown.')
    dv.add(f'B2:B{max(500,len(rows)+1)}')
    ws.add_data_validation(dv)
    # Show the actual glucose measurement time when a BG After cell is selected.
    if after_times:
        for offset,observed_at in enumerate(after_times):
            if observed_at is None:continue
            note=DataValidation(type='custom',formula1='TRUE',allow_blank=True,showInputMessage=True,
                                showErrorMessage=False,promptTitle='Actual glucose reading time',
                                prompt=pd.Timestamp(observed_at).strftime('%d %b %Y, %I:%M:%S %p'))
            note.add(f'G{offset+2}')
            ws.add_data_validation(note)
    ws.freeze_panes='A2'
    ws.sheet_view.selection[0].activeCell='A2';ws.sheet_view.selection[0].sqref='A2'
    out=BytesIO();wb.save(out)
    return out.getvalue()


def export_log_sheet(pump:pd.DataFrame,glucose_bytes:bytes,start:date,end:date,template_path:Path):
    if end<start:raise LogSheetProblem('End date must be on or after start date.')
    if (end-start).days>30:raise LogSheetProblem('Choose a range of up to 31 days per log sheet.')
    rows,unit,times=build_rows(pump,glucose_bytes,start,end,include_after_times=True)
    return generate_xlsx(rows,template_path,after_times=times),len(rows),unit
