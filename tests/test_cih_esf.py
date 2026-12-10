import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

from fetch_monthly_chen_indicators import Collector, month_shift, parse_cih_esf_html
from history_store import CIH_CITIES, CIH_URL, cih_esf_payload, load_json, update_history


def fixture(period='2026-11'):
    national = {'city': '全国(百城)', 'average': 12303, 'median': 9278,
                'averageHuanBi': -0.5899, 'averageTongBi': -6.3912}
    city_values = [
        [55196,50429,.0152,-2.6656], [59649,53512,-.8248,-8.2098],
        [62270,54842,-.4818,-4.1211], [31855,28425,-.6352,-6.7548],
        [30743,27734,-1.0552,-7.1345], [15825,14473,-.8798,-7.062],
    ]
    city_date = period.replace('-', '年') + '月'
    return {'topInfoDate': period.replace('-', '.'),
            'chartData': [{**national, 'date':month_shift(period, delta)} for delta in range(-11,1)],
            'cityIndexInfo': [dict(city=city+'市', date=city_date,
                **dict(zip(['average','median','averageHuanBi','averageTongBi'], values)))
                for city, values in zip(CIH_CITIES, city_values)] +
                [dict(city='另一城市', date=city_date)]}


def html(data):
    return '<script>window.__INITIAL_STATE__ = '+json.dumps({'data':data},ensure_ascii=False)+';</script>'


class CihEsfTests(unittest.TestCase):
    def test_extract_continuous_series_and_exact_city_observations(self):
        data = fixture()
        data['chartData'].reverse()
        block = parse_cih_esf_html(html(data))
        self.assertEqual(block['source'], CIH_URL)
        self.assertEqual(block['period'], '2026-11')
        self.assertEqual(len(block['national']), 12)
        self.assertEqual(block['national'][0]['period'], '2025-12')
        self.assertEqual(block['national'][-1]['averageTongBi'], -6.3912)
        self.assertEqual(set(block['cities']), set(CIH_CITIES))
        self.assertEqual(block['cities']['上海']['average'],55196)
        self.assertEqual(block['cities']['上海']['median'],50429)
        self.assertEqual(block['cities']['杭州']['averageHuanBi'],-1.0552)

    def test_malformed_results_do_not_pass(self):
        with self.assertRaises(ValueError):
            parse_cih_esf_html('<title>maintenance</title>')
        for key, change in [
            ('chartData', lambda data: data.pop(4)),
            ('cityIndexInfo', lambda data: data[0].update(date='2026年10月')),
            ('cityIndexInfo', lambda data: data[0].update(average='n/a')),
            ('cityIndexInfo', lambda data: data.append(data[0])),
            ('cityIndexInfo', lambda data: data.pop(0)),
        ]:
            with self.subTest(key=key):
                data=fixture()
                change(data[key])
                with self.assertRaises(ValueError):
                    parse_cih_esf_html(html(data))

    def test_collector_uses_published_date_and_contains_errors(self):
        collector = Collector.__new__(Collector)
        collector.cutmonth = '2026-12'
        collector.series = {}
        with patch.object(Collector, 'get', return_value=Mock(content=html(fixture()).encode())) as get:
            self.assertEqual(collector.cih_esf()['status'],'OK')
            get.assert_called_once_with('cih_esf_100',CIH_URL)
            collector.cutmonth='2026-10'
            self.assertEqual(collector.cih_esf()['status'],'NEED_WEB')
        with patch.object(Collector, 'get', return_value=Mock(content=b'maintenance')):
            self.assertEqual(collector.cih_esf()['status'],'NEED_WEB')

    def test_incremental_history_is_idempotent_and_survives_failure(self):
        def snapshot(block):
            return {'as_of':'2026-12-10','generated_at':'2026-12-10T00:00:00Z',
                    'indicators':{},'summary':{'counts':{'OK':0,'NEED_WEB':0}},
                    'series':{'cih_esf_100':block}}
        initial = parse_cih_esf_html(html(fixture()))
        following = parse_cih_esf_html(html(fixture('2026-12')))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'indicators_history.json'
            self.assertEqual(update_history(snapshot(initial),path)['changed_records'],18)
            self.assertEqual(update_history(snapshot(initial),path)['changed_records'],0)
            self.assertEqual(update_history(snapshot(following),path)['changed_records'],7)
            failed={'status':'NEED_WEB'}
            self.assertEqual(update_history(snapshot(failed),path)['changed_records'],0)
            history=load_json(path,{})
            self.assertEqual(len(history['cih_esf_100_national']),13)
            payload=cih_esf_payload(history,failed,'2026-12-10')
            self.assertEqual(payload['status'],'STALE')
            self.assertEqual(len(payload['national']),12)
            self.assertTrue(all(len(rows)==2 for rows in payload['city_history'].values()))
            self.assertEqual(payload['cities']['上海']['period'],'2026-12')
            self.assertEqual(cih_esf_payload(history,initial,'2026-11-30')['cities']['上海']['period'],'2026-11')
