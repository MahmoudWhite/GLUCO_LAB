import io
import unittest
from types import SimpleNamespace
from patient_greeting import extract_patient_first_name


def upload(text, filename='pump.csv'):
    return SimpleNamespace(file=io.BytesIO(text.encode('utf-8')), filename=filename)

class GreetingTests(unittest.TestCase):
    def test_explicit_pump_header_and_rewind(self):
        data=upload('Patient Name,Alex Smith\nDate,Time,Basal Rate (U/h)\n2026/11/19,10:00,0.6\n')
        self.assertEqual(extract_patient_first_name(data), 'Alex')
        self.assertEqual(data.file.tell(), 0)
    def test_inline_label(self):
        self.assertEqual(extract_patient_first_name(upload('Patient Name: Salma Zaiter\nHeader 2\n')), 'Salma')
    def test_no_patient_guess(self):
        self.assertIsNone(extract_patient_first_name(upload('Device,MiniMed\nDoctor,Alex Smith\n')))
    def test_pii_not_returned(self):
        self.assertIsNone(extract_patient_first_name(upload('Patient Name,john@example.org\n')))
    def test_medtronic_patient_colon_label(self):
        self.assertEqual(extract_patient_first_name(upload('Patient: Alex Smith\nDate,Time\n')), 'Alex')
    def test_medtronic_patient_field(self):
        self.assertEqual(extract_patient_first_name(upload('Patient,Alex Smith\nDate,Time\n')), 'Alex')
    def test_json_patient(self):
        data=upload('{"patient":{"firstName":"Lina"},"data":[]}',filename='device.json')
        self.assertEqual(extract_patient_first_name(data), 'Lina')

if __name__=='__main__': unittest.main()


def test_carelink_header_value_rows():
    value = upload('Last Name,First Name,Patient ID,System ID,Start Date\n"Smith","Alex","","",2026-11-17\nPatient DOB,,,,\n-------,MiniMed 640G,Pump\n')
    assert extract_patient_first_name(value) == 'Alex'

def test_carelink_surname_is_not_used_as_first_name():
    value = upload('Last Name,First Name,Patient ID\n"Smith","",1234\n')
    assert extract_patient_first_name(value) is None
