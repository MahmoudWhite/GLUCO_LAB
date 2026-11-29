"""Regression: calendar & estimated HbA1c use full uploaded sensor history."""
from datetime import datetime, timedelta
from io import BytesIO
from app import analyze_libre_only, analyze_files
from pathlib import Path


def long_libre_upload():
    start=datetime(2026,7,1,0,0)
    lines=['Export','Device Timestamp,Record Type,Historic Glucose (mg/dL)']
    for n in range(130):
        for hour in (0, 12):
            stamp=start+timedelta(days=n,hours=hour)
            lines.append(f'{stamp:%d/%m/%Y %H:%M:%S},0,{140+(n%20)}')
    return ('\n'.join(lines)+'\n').encode()


def test_sensor_only_calendar_and_hba1c_from_complete_file():
    output=analyze_libre_only(BytesIO(long_libre_upload()))
    lib=output['libre']
    assert len(lib['daily'])<=15
    assert len(lib['all_daily'])==130
    assert lib['all_data_date_span']['from']=='2026-07-01'
    assert lib['all_data_date_span']['to']=='2026-11-07'
    assert lib['summary']['estimated_hba1c_3m_enough_data'] is True
    assert lib['summary']['estimated_hba1c_3m'] is not None


def test_sensor_and_pump_calendar_and_hba1c_from_complete_file():
    pump=(Path(__file__).resolve().parents[1]/'samples'/'example_medtronic.csv').read_bytes().replace(b'2026/11/14',b'2026/11/03').replace(b'2026/11/17',b'2026/11/04')
    output=analyze_files(BytesIO(long_libre_upload()),BytesIO(pump))
    lib=output['libre']
    assert len(lib['all_daily'])==130
    assert lib['summary']['estimated_hba1c_3m_enough_data'] is True
