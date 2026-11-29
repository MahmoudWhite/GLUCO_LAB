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
LOGO_HEADER_COLOR = 'FFFFC000'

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
            rows.append([day.strftime('%a, %b %d %Y'),None,None,None,None,None,None,None,None])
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
            rows.append([day.strftime('%a, %b %d %Y') if i==0 else None,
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
    """Recreate the supplied styled sheet using a sanitised XLSX template.

    Only *style* components are shipped. Output contains no historical food
    descriptions, comments, hidden cells, or shared strings from the source.
    """
    with ZipFile(template_path) as original:
        sheet=ET.fromstring(original.read('xl/worksheets/sheet1.xml'))
        area=sheet.find(q('sheetData'))
        prototypes=list(area)
        header,begin,middle,ending=prototypes[0],prototypes[1],prototypes[2],prototypes[7]
        for proto in prototypes[:8]:
            cells=[c for c in proto if c.tag==q('c')]
            last=cells[-1]
            extra=copy.deepcopy(last)
            ref=extra.get('r','H1');extra.set('r','I'+''.join(x for x in ref if x.isdigit()))
            proto.append(extra)
            if proto.get('spans'):proto.set('spans','1:9')
        cols=sheet.find(q('cols'))
        if cols is not None:
            tail=[c for c in cols if c.get('min')=='9'][0]
            tail.set('min','10')
            nine=copy.deepcopy([c for c in cols if c.get('min')=='8'][0])
            nine.set('min','9');nine.set('max','9');nine.set('width','24.7109375')
            cols.insert(list(cols).index(tail),nine)
        for r in list(area):area.remove(r)
        header=copy.deepcopy(header)
        for j,cell in enumerate(header):
            if cell.tag==q('c') and j<len(HEADERS):_replace_cell(cell,HEADERS[j])
        area.append(header)
        merges=[];block_start=2
        for idx, values in enumerate(rows):
            n=idx+2
            is_new=values[0] is not None
            next_new=idx==len(rows)-1 or rows[idx+1][0] is not None
            if is_new:
                if n>block_start:merges.append((block_start,n-1))
                block_start=n
            r=copy.deepcopy(begin if is_new else ending if next_new else middle)
            r.set('r',str(n))
            for c in list(r):
                if c.tag==q('c'):
                    ref=c.attrib.get('r','A2');col=''.join(x for x in ref if x.isalpha())
                    index=ord(col)-ord('A')
                    c.set('r',f'{col}{n}')
                    _replace_cell(c,values[index] if index<len(values) else None)
            area.append(r)
        if len(rows)>1 and (len(rows)+1)>block_start:merges.append((block_start,len(rows)+1))
        merged=sheet.find(q('mergeCells'))
        if merged is not None:
            for child in list(merged):merged.remove(child)
            for first,last in merges:
                if last>first:ET.SubElement(merged,q('mergeCell'),{'ref':f'A{first}:A{last}'})
            merged.set('count',str(len(merged)))
        # Always provide an Excel dropdown for Reason / Meal Type, including
        # blank rows below the currently generated events for future edits.
        # The event categories are included so auto-filled values remain valid.
        dv=sheet.find(q('dataValidations'))
        if dv is None:
            dv=ET.Element(q('dataValidations'))
            # Per SpreadsheetML order, validations follow conditional formatting
            # and precede hyperlinks/printOptions/pageMargins.
            before={'hyperlinks','printOptions','pageMargins','pageSetup',
                    'headerFooter','rowBreaks','colBreaks','drawing','legacyDrawing',
                    'extLst'}
            insertion=next((i for i,c in enumerate(sheet) if c.tag.rsplit('}',1)[-1] in before),len(sheet))
            sheet.insert(insertion,dv)
        for child in list(dv):dv.remove(child)
        validation=ET.SubElement(dv,q('dataValidation'),{
            'type':'list','allowBlank':'1','showDropDown':'0',
            'showInputMessage':'1','showErrorMessage':'1',
            'errorStyle':'stop','sqref':f'B2:B{max(500,len(rows)+1)}',
            'promptTitle':'Reason / Meal Type',
            'prompt':'Select a meal or recorded event category.',
            'errorTitle':'Choose a category',
            'error':'Please choose a value from the dropdown.'
        })
        ET.SubElement(validation,q('formula1')).text='"'+','.join(REASON_CATEGORIES)+'"'
        # Show the *actual* glucose measurement time when the user selects
        # a BG After cell, without changing the original eight-column layout
        # or turning numeric glucose values into strings.
        if after_times:
            for offset, observed_at in enumerate(after_times):
                if observed_at is None:
                    continue
                n=offset+2
                note=ET.SubElement(dv,q('dataValidation'),{
                    'type':'custom','allowBlank':'1','showInputMessage':'1',
                    'showErrorMessage':'0','sqref':f'G{n}',
                    'promptTitle':'Actual glucose reading time',
                    'prompt':pd.Timestamp(observed_at).strftime('%d %b %Y, %I:%M:%S %p')
                })
                ET.SubElement(note,q('formula1')).text='TRUE'
        dv.set('count',str(len(dv)))
        dim=sheet.find(q('dimension'))
        if dim is not None:dim.set('ref',f'A1:I{len(rows)+1}')
        # Keep source header, row styles, conditional formatting, and widths.
        # Only recolor the template's header fill (identified by row-one styles).
        styles=ET.fromstring(original.read('xl/styles.xml'))
        cell_xfs=styles.find(q('cellXfs'))
        fills=styles.find(q('fills'))
        header_fill_ids={int(cell_xfs[int(c.get('s','0'))].get('fillId','0'))
                         for c in header if c.tag==q('c')}
        for fill_id in header_fill_ids:
            pattern=fills[fill_id].find(q('patternFill'))
            if pattern is not None and pattern.get('patternType')=='solid':
                foreground=pattern.find(q('fgColor'))
                if foreground is None:foreground=ET.SubElement(pattern,q('fgColor'))
                foreground.attrib.clear()
                foreground.set('rgb',LOGO_HEADER_COLOR)
        out=BytesIO()
        with ZipFile(out,'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
            for name in original.namelist():
                if name=='xl/worksheets/sheet1.xml':
                    data=ET.tostring(sheet,encoding='utf-8',xml_declaration=True)
                elif name=='xl/styles.xml':
                    data=ET.tostring(styles,encoding='utf-8',xml_declaration=True)
                else:
                    data=original.read(name)
                z.writestr(name,data)
        return out.getvalue()


def export_log_sheet(pump:pd.DataFrame,glucose_bytes:bytes,start:date,end:date,template_path:Path):
    if end<start:raise LogSheetProblem('End date must be on or after start date.')
    if (end-start).days>30:raise LogSheetProblem('Choose a range of up to 31 days per log sheet.')
    rows,unit,times=build_rows(pump,glucose_bytes,start,end,include_after_times=True)
    return generate_xlsx(rows,template_path,after_times=times),len(rows),unit
