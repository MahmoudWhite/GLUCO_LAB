"""Regressions for per-file validation and a confirmed first-name greeting."""
from fastapi.testclient import TestClient
from app import app
from pathlib import Path

client=TestClient(app)

def test_pump_validates_actual_rows_and_name_header():
    text=("Last Name,First Name,Patient ID\nSmith,Alex,\n"+
          "Date,Time,Basal Rate (U/h)\n2026/11/19,10:00:00,0.6\n2026/11/19,11:00:00,0.8\n")
    response=client.post('/api/validate-upload', data={'kind':'pump','pump_device':'minimed600'},
                         files={'file':('medtronic.csv',text.encode(),'text/csv')})
    assert response.status_code==200
    assert response.json()['ok'] is True
    assert response.json()['greeting_first_name']=='Alex'

def test_invalid_csv_rejected_not_green():
    response=client.post('/api/validate-upload',data={'kind':'sensor'},
                         files={'file':('sensor.csv',b'bad,bad\nfoo,bar\n','text/csv')})
    assert response.status_code==422
    assert response.json()['ok'] is False

def test_client_requires_validated_state_and_version():
    html=(Path(__file__).resolve().parents[1]/'index.html').read_text()
    assert 'uploadChecks.libreFile.state!=="valid"' in html
    assert 'uploadChecks.pumpFile.state!=="valid"' in html
    assert "'/api/validate-upload'" in html
    assert '.analyze:disabled{cursor:not-allowed!important' in html
    assert 'data.version!=="2.16-log-sheet-export"' in html
