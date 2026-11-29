"""Synthetic, non-patient data for GLUCOLAB pattern tests."""
import io
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import InputError, LibreAnalyzer, PumpAnalyzer, analyze_files, app
from fastapi.testclient import TestClient


def pump_csv(with_marker=False):
    rows = [
        'Device export',
        'Date,Time,Basal Rate (U/h),Event Marker',
        '2026/11/17,00:00:00,0.60,',
        '2026/11/17,06:00:00,0.75,',
        '2026/11/17,10:00:00,0.85,',
        '2026/11/17,22:00:00,0.65,',
    ]
    if with_marker:
        rows.append('2026/11/14,08:30:00,,Basal profile changed')
    return ('\n'.join(rows)+'\n').encode()


def libre_csv(low=False, conflict=False, mixed=False):
    """Three full days of 15-minute readings shaped like an aggregate-day graph.

    00-06 in range, 06-10 high, 10-22 in range (or low), 22-24 high.
    Repeated low episodes at 12:00 on adjacent dates sit inside the in-range block.
    """
    rows = ['LibreView export', 'Device Timestamp,Record Type,Historic Glucose (mg/dL)']
    for day in (15,16,17):
        for hour in range(24):
            for minute in (0,15,30,45):
                if 6 <= hour < 10: value = 215
                elif hour >= 22: value = 205
                elif 10 <= hour < 22: value = 60 if low else 125
                else: value = 120
                if mixed and 10 <= hour < 22: value = 300 if hour < 15 else 150
                if hour == 12 and minute < 30 and day in (15,16): value = 55
                rows.append(f'{day}/11/2026 {hour:02d}:{minute:02d},0,{value}')
        if conflict and day in (15,16):
            rows.extend([f'{day}/11/2026 06:35,0,60', f'{day}/11/2026 06:50,0,90'])
    return ('\n'.join(rows)+'\n').encode()


class PatternTests(unittest.TestCase):
    def analyze(self, **kwargs):
        return analyze_files(libre_csv(**kwargs),pump_csv(with_marker=True))['pattern']

    def test_above_range_segment_gets_one_step_for_multiple_hours(self):
        p=self.analyze()
        self.assertEqual(p['status'],'review_only')
        seg=next(s for s in p['segments'] if s['start']=='06:00')
        self.assertEqual(seg['end'],'10:00')
        self.assertEqual(seg['action'],'high')
        self.assertGreater(seg['change'],0)
        self.assertLessEqual(seg['change'],seg['original_rate']*0.10+1e-9)  # +10% cap
        self.assertAlmostEqual(seg['change']/0.05,round(seg['change']/0.05),places=6)  # whole pump steps
        self.assertAlmostEqual(seg['illustrative_rate'],seg['original_rate']+seg['change'],places=6)
        self.assertIn('06:00',seg['high_hours'])
        self.assertIn('07:00',seg['high_hours'])

    def test_typical_glucose_in_range_means_no_modification(self):
        p=self.analyze()
        for start in ('00:00','10:00'):
            seg=next(s for s in p['segments'] if s['start']==start)
            self.assertEqual(seg['action'],'unchanged')
            self.assertEqual(seg['change'],0.0)
            self.assertEqual(seg['illustrative_rate'],seg['original_rate'])
        # Repeated low readings at 12:00 do not override an in-range typical glucose.
        hour=p['hourly_evidence'][12]
        self.assertEqual(len(hour['low_consecutive_pairs']),1)

    def test_segment_mostly_in_range_is_not_changed_even_if_average_is_high(self):
        # 10:00-15:00 at 300, 15:00-22:00 at 150: average 212 but the line is in range 58% of the time.
        p=self.analyze(mixed=True)
        seg=next(s for s in p['segments'] if s['start']=='10:00')
        self.assertGreater(seg['typical_glucose'],180)
        self.assertEqual(seg['action'],'unchanged')
        self.assertEqual(seg['change'],0.0)

    def test_typical_glucose_below_range_yields_one_decrease(self):
        p=self.analyze(low=True)
        seg=next(s for s in p['segments'] if s['start']=='10:00')
        self.assertEqual(seg['action'],'low')
        self.assertLess(seg['change'],0)
        self.assertGreaterEqual(seg['change'],-seg['original_rate']*0.10-1e-9)  # -10% cap
        self.assertAlmostEqual(seg['illustrative_rate'],seg['original_rate']+seg['change'],places=6)

    def test_last_segment_above_range_increases(self):
        p=self.analyze()
        seg=next(s for s in p['segments'] if s['start']=='22:00')
        self.assertEqual(seg['action'],'high')
        self.assertGreater(seg['change'],0)
        self.assertLessEqual(seg['change'],seg['original_rate']*0.10+1e-9)

    def test_conflicting_patterns_are_not_changed(self):
        p=self.analyze(conflict=True)
        seg=next(s for s in p['segments'] if s['start']=='06:00')
        self.assertEqual(seg['action'],'conflict')
        self.assertEqual(seg['change'],0.0)
        self.assertEqual(seg['illustrative_rate'],seg['original_rate'])

    def test_missing_edit_time_uses_all_libre_history_and_warns(self):
        result=analyze_files(libre_csv(),pump_csv())
        p=result['pattern']
        self.assertEqual(p['status'],'review_only_unknown_edit')
        self.assertIsNone(p['last_edit'])
        self.assertEqual(p['glucose_readings'],result['libre']['summary']['readings'])
        self.assertGreater(len(p['segments']),0)
        self.assertTrue(any('NOT verified' in w for w in p['warnings']))

    def test_explicit_export_event_anchors_analysis(self):
        p=self.analyze()
        self.assertEqual(p['anchor_source'],'explicit pump event')
        self.assertEqual(p['last_edit'],'2026-11-14 08:30')
        self.assertGreater(len(p['segments']),0)

    def test_no_manual_timestamp_input_field(self):
        html=(Path(__file__).resolve().parents[1]/'index.html').read_text()
        self.assertNotIn('id="basalEdit"',html)
        self.assertNotIn('Last basal profile edit</h2>',html)
        self.assertNotIn('form.append("last_basal_edit"',html)
        self.assertIn('checkConnection()',html)

    def test_streamed_files_and_upload_endpoint_two_files_only(self):
        p=analyze_files(io.BytesIO(libre_csv()),io.BytesIO(pump_csv()))
        self.assertEqual(p['pattern']['status'],'review_only_unknown_edit')
        with TestClient(app) as client:
            health=client.get('/api/health')
            self.assertEqual(health.status_code,200)
            homepage=client.get('/')
            self.assertEqual(homepage.status_code,200)
            self.assertNotIn('basalEdit',homepage.text)
            result=client.post('/api/analyze', files={
                'libre_file':('any_name.csv',libre_csv(),'text/csv'),
                'pump_file':('other_name.csv',pump_csv(),'text/csv')})
            self.assertEqual(result.status_code,200, result.text)
            self.assertEqual(result.json()['pattern']['segments_changed'],2)
            self.assertIsNone(result.json()['pattern']['last_edit'])


if __name__ == '__main__':
    unittest.main()


class BasalStepFormulaTests(unittest.TestCase):
    def test_bigger_error_gives_bigger_or_equal_step(self):
        from app import basal_step
        small=basal_step(1.2,150,1.0,24)['delta']; large=basal_step(1.2,250,1.0,24)['delta']
        self.assertGreater(small,0); self.assertGreaterEqual(large,small)

    def test_never_exceeds_caps(self):
        from app import basal_step
        up=basal_step(0.65,400,1.0,15)['delta']; down=basal_step(0.65,40,1.0,15)['delta']
        self.assertLessEqual(up,0.65*0.10+1e-9); self.assertGreaterEqual(down,-0.65*0.10-1e-9)

    def test_pump_increment(self):
        from app import pump_increment
        self.assertEqual(pump_increment(0.8),0.05); self.assertEqual(pump_increment(1.0),0.05)

    def test_low_glucose_decreases_and_flagged_segment_moves_at_least_one_step(self):
        from app import basal_step
        self.assertLess(basal_step(1.0,60,1.0,24)['delta'],0)
        self.assertGreaterEqual(abs(basal_step(1.0,181,0.5,24)['delta']),0.05)

    def test_never_above_pump_maximum(self):
        from app import basal_step
        r=basal_step(2.55,300,1.0,60); self.assertLessEqual(2.55+r['delta'],2.60+1e-9)
        r=basal_step(2.60,300,1.0,60); self.assertEqual(r['delta'],0.0); self.assertTrue(r['at_max'])

    def test_missing_daily_total_uses_fixed_proportion(self):
        from app import basal_step
        r=basal_step(1.0,200,1.0,None); self.assertIsNone(r['isf']); self.assertGreater(r['delta'],0)
