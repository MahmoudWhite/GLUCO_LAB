"""Optional, conservative greeting extraction from explicit patient-name metadata.

Never guess identity from filenames, contact people, device names or clinicians.
Only a first name is returned to the dashboard. No persistence.
"""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

PATIENT_KEYS = {'patient name','patient full name','name of patient','patient','patient first name','first name', 'firstname', 'patient firstname', 'patient name (first last)', 'patient name (last first)', 'patient first', 'patient fullname'}
FORBIDDEN = {'unknown','anonymous','n/a','na','none','patient','name','null','test','demo','-', 'user','date','time','device','model','carelink','minimed','glucose','basal','rate','serial','report'}
LABEL = re.compile(r'(?i)^\s*(patient\s+(?:full\s+)?name|name\s+of\s+patient|patient\s+first\s*name|first\s*name|patient)\s*[:=]\s*(.+?)\s*$')


def _clean(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    value = re.sub(r'\s+', ' ', value).strip().strip('"\'')
    # Reject phone numbers, emails, IDs and machine-generated values.
    if not value or len(value) > 80 or re.search(r'[@<>/\\\d]', value):
        return None
    if re.search(r'(?i)\b(?:dr|doctor|clinic|hospital|physician|provider|device|pump|sensor|report)\b', value):
        return None
    if not all(ch.isalpha() or ch.isspace() or ch in "-'.’" for ch in value):
        return None
    first = value.split(',')[-1].strip().split()[0].strip("-'.’")
    if len(first) < 2 or len(first) > 35 or first.casefold() in FORBIDDEN:
        return None
    return first


def _parse_rows(rows: list[list[object]]) -> str | None:
    # CareLink export: first row is a column-header list (Last Name, First Name,
    # Patient ID, ...), followed by a values row (surname, given name, ...).
    # Read only an explicit First Name header, never infer from the surname.
    for header, values in zip(rows[:15], rows[1:16]):
        if not header or not values:
            continue
        for idx, label in enumerate(header[:15]):
            key = re.sub(r'\s+', ' ', str(label or '').lower().strip(' :='))
            if key in {'first name', 'patient first name', 'firstname', 'patient firstname'} and idx < len(values):
                name = _clean(values[idx])
                if name:
                    return name
    # Glooko / Omnipod 5 CSV: first line is "Name:First Last,Date range:...".
    # Only accepted together with the Date range field of that export header.
    for row in rows[:2]:
        values = [str(x or '').strip() for x in row[:6]]
        if any(v.lower().startswith('date range:') for v in values):
            for value in values:
                match = re.match(r'(?i)^name\s*:\s*(.+)$', value)
                if match:
                    name = _clean(match.group(1))
                    if name:
                        return name
    for row in rows[:70]:
        values = [str(x or '').strip() for x in row[:15]]
        for value in values:
            match = LABEL.match(value)
            if match:
                name = _clean(match.group(2))
                if name:
                    return name
        # Some device exports split the label and value across CSV fields.
        for idx, value in enumerate(values[:-1]):
            key = re.sub(r'\s+', ' ', value.lower().strip(' :='))
            if key in PATIENT_KEYS:
                name = _clean(values[idx+1])
                if name:
                    return name
    return None


def extract_patient_first_name(upload) -> str | None:
    """Read a small metadata prefix, restoring the file cursor for device parsing."""
    if upload is None or not getattr(upload, 'filename', None):
        return None
    suffix = Path(upload.filename).suffix.lower()
    f = upload.file
    position = f.tell()
    try:
        f.seek(0)
        if suffix in {'.csv', '.tsv'}:
            raw = f.read(32768)
            for encoding in (('utf-16',) if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else ('utf-8-sig','cp1252')):
                try:
                    data=raw.decode(encoding)
                    for sep in (('\t',',',';') if suffix=='.tsv' else (',','\t',';')):
                        name = _parse_rows(list(csv.reader(io.StringIO(data),delimiter=sep))[:70])
                        if name: return name
                except (UnicodeError,csv.Error,ValueError):
                    continue
        if suffix=='.json':
            try:
                obj=json.load(f)
                if isinstance(obj,dict):
                    for key in ('patient_name','patientName','patientFullName','patient_first_name','patientFirstName'):
                        name=_clean(obj.get(key))
                        if name:return name
                    patient=obj.get('patient')
                    if isinstance(patient,dict):
                        for key in ('firstName','first_name','name','fullName'):
                            name=_clean(patient.get(key))
                            if name:return name
            except (UnicodeError,ValueError,TypeError):
                pass
        if suffix=='.xlsx':
            from openpyxl import load_workbook
            wb=load_workbook(f,read_only=True,data_only=True)
            try:
                for sheet in wb.worksheets[:3]:
                    rows=list(sheet.iter_rows(min_row=1,max_row=70,max_col=15,values_only=True))
                    name=_parse_rows(rows)
                    if name:return name
            finally:
                wb.close()
    except (OSError,ValueError,TypeError,ImportError):
        return None
    finally:
        f.seek(position)
    return None
