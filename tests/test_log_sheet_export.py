from datetime import date
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile

import pandas as pd
from fastapi.testclient import TestClient

from app import app, ROOT
from log_sheet import pump_events, build_rows, export_log_sheet


def sample_pump():
    return pd.DataFrame([
      {'Date':'2026/11/14','Time':'07:55:00','Basal Rate (U/h)':'',
       'BWZ Carb Input (grams)':'40','BWZ BG Input (mg/dL)':'135',
       'BWZ Correction Estimate (U)':'0','Bolus Volume Delivered (U)':''},
      {'Date':'2026/11/14','Time':'08:00:00','Basal Rate (U/h)':'',
       'BWZ Carb Input (grams)':'','Bolus Volume Delivered (U)':'6.4'},
      {'Date':'2026/11/14','Time':'11:00:00','Basal Rate (U/h)':'',
       'BWZ Carb Input (grams)':'0','BWZ BG Input (mg/dL)':'230',
       'BWZ Correction Estimate (U)':'3','Bolus Volume Delivered (U)':''},
      {'Date':'2026/11/14','Time':'11:03:00','Basal Rate (U/h)':'',
       'BWZ Carb Input (grams)':'','Bolus Volume Delivered (U)':'3'},
    ])


def sample_glucose():
    return b'Record Type,Device Timestamp,Historic Glucose (mg/dL)\n' + b'0,2026/11/14 07:55:00,135\n0,2026/11/14 09:55:00,180\n0,2026/11/14 11:00:00,230\n0,2026/11/14 13:00:00,210\n'


def test_log_sheet_carbs_bolus_correction_and_nearest_two_hours():
    rows, unit = build_rows(sample_pump(),sample_glucose(),date(2026,11,14),date(2026,11,14))
    assert unit=='mg/dL'
    assert len(rows)==2
    assert rows[0][1]=='Carb entry / bolus'
    assert rows[0][3]==135
    assert rows[0][4]=='40 g'
    assert rows[0][5]==6.4
    assert rows[0][6]==180
    assert rows[0][7] is None
    assert rows[1][1]=='Correction bolus'
    assert rows[1][4] is None
    assert rows[1][5]==3
    assert rows[1][6]==210


def test_export_preserves_exact_header_styles_and_food_empty():
    workbook, count, unit=export_log_sheet(sample_pump(),sample_glucose(),
        date(2026,11,14),date(2026,11,15),ROOT/'assets'/'log_style_template.xlsx')
    assert count==3  # includes empty Nov 15 day
    from openpyxl import load_workbook
    sheet=load_workbook(BytesIO(workbook)).active
    text=' | '.join(str(c.value) for row in sheet.iter_rows() for c in row if c.value is not None)
    assert 'Carbs' in text and 'Unites' in text
    assert 'Food' not in text  # template column says 'Meal info', not 'Food'
    assert 'Meal info' in text and 'Notes' in text
    assert '40 g' in text and 'Carb entry / bolus' in text
    assert 'penut bar' not in text
    assert sheet['A1'].fill.fgColor.rgb in __import__('log_sheet').LOGO_HEADER_COLORS


def test_export_endpoint_date_validation():
    c=TestClient(app)
    response=c.post('/api/export-log-sheet', data={'start_date':'2026-11-14','end_date':'2026-12-25','pump_device':'minimed600'},
      files={'libre_file':('sensor.csv',b'x','text/csv'),'pump_file':('pump.csv',b'y','text/csv')})
    assert response.status_code==422
    assert '31' in response.json()['error']


def test_reason_column_dropdown_in_generated_log():
    from xml.etree import ElementTree as ET
    workbook, _, _=export_log_sheet(sample_pump(),sample_glucose(),
        date(2026,11,14),date(2026,11,15),ROOT/'assets'/'log_style_template.xlsx')
    with ZipFile(BytesIO(workbook)) as z:
        sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    validations=sheet.findall('x:dataValidations/x:dataValidation',ns)
    assert len(validations)>=1
    validation=validations[0]
    assert validation.get('sqref')=='B2:B500'
    options=validation.find('x:formula1',ns).text
    assert 'Breakfast' in options and 'Dinner' in options
    assert 'Carb entry / bolus' in options and 'Correction bolus' in options
    assert 'Low glucose (sensor)' in options


def test_log_sheet_after_two_hours_never_uses_early_reading():
    data = (b'Record Type,Device Timestamp,Historic Glucose (mg/dL)\n'
            b'0,2026/11/14 07:55:00,135\n'
            b'0,2026/11/14 09:54:00,150\n'
            b'0,2026/11/14 10:02:00,161\n'
            b'0,2026/11/14 11:00:00,230\n'
            b'0,2026/11/14 13:15:00,200\n')
    rows, _ = build_rows(sample_pump(), data, date(2026,11,14), date(2026,11,14))
    assert rows[0][6] == 161  # 10:02, not the closer 09:54 before +2h
    assert rows[1][6] == 200  # 13:15, first after 13:00


def test_log_sheet_after_two_hours_ignores_very_late_reading():
    data = (b'Record Type,Device Timestamp,Historic Glucose (mg/dL)\n'
            b'0,2026/11/14 07:55:00,135\n'
            b'0,2026/11/14 09:54:00,150\n'
            b'0,2026/11/14 12:00:00,160\n')
    rows, _ = build_rows(sample_pump(), data, date(2026,11,14), date(2026,11,14))
    assert rows[0][6] is None


def test_only_excel_log_low_episodes_start_below_80():
    pump = pd.DataFrame(columns=sample_pump().columns)
    data = (b'Record Type,Device Timestamp,Historic Glucose (mg/dL)\n'
            b'0,2026/11/14 12:00:00,82\n'
            b'0,2026/11/14 12:05:00,79\n'
            b'0,2026/11/14 12:10:00,71\n'
            b'0,2026/11/14 12:15:00,80\n'
            b'0,2026/11/14 12:20:00,78\n')
    rows, _ = build_rows(pump,data,date(2026,11,14),date(2026,11,14))
    lows=[r for r in rows if r[1]=='Low glucose (sensor)']
    assert len(lows)==2
    assert [r[3] for r in lows]==[79,78]


def test_bg_after_cells_show_actual_observation_time_on_selection():
    from xml.etree import ElementTree as ET
    workbook, _, _=export_log_sheet(sample_pump(),sample_glucose(),
        date(2026,11,14),date(2026,11,15),ROOT/'assets'/'log_style_template.xlsx')
    with ZipFile(BytesIO(workbook)) as z:
        sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    validations=sheet.findall('x:dataValidations/x:dataValidation',ns)
    time_note=next(v for v in validations if v.get('sqref')=='G2')
    assert '09:55:00 AM' in time_note.get('prompt')
    assert time_note.get('showInputMessage')=='1'
