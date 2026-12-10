import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text())


class DashboardV42Tests(unittest.TestCase):
    def test_scoring_dimensions_and_rule_boundaries(self):
        script = r"""
const assert = require('node:assert/strict');
const {scoreCycle} = require('./scripts/cycle_score');
const rows = (periods, values, key = 'value') => periods.map((period,i)=>({period,[key]:values[i]}));
const months = ['2026-08','2026-09','2026-10'];
const quarters = ['2026-03','2026-06','2026-09'];
const scoped = (scope, revenue, profit) => ({quarters:[{period:'2026-09-30',result:{
  [scope]:{revenue_yoy_pct:revenue,profit_yoy_pct:profit},
}}]});
const seed = {
  household_leverage:{latest:{period:'2026-09',broad_household_leverage_ratio_est:61.9}},
  corporate_income:{indices:{
    '000300':scoped('excluding_insurance_nonbank',5.13,7.24),
    '000905':scoped('full',8.25,20.04),
  }},
  indicators:{core_cpi_yoy:{value:0.8,status:'OK'},ppi_yoy:{value:5.3,status:'OK'}},
  history:{
    national:rows(months,[-1,-2,-3],'loan_yoy').map((row,i)=>({...row,term_share:73+i})),
    sh:rows(months,[1.58,.91,.53],'loan_yoy'),bj:rows(months,[-1.6,-2.4,-2.6],'loan_yoy'),
    gdp_nominal_yoy_ytd:rows(quarters,[4.94,5.43,5.63]),gdp_real_yoy_ytd:rows(quarters,[5,4.7,4.6]),
    pessimism_quarterly:rows(quarters,[63.5,63,63.79]),m2_yoy:rows(months,[7.5,7.2,7.1]),
  },
  cross_validation_series:{series:{
    pku_ant_micro_business:{'2026-Q4':{period:'2026-Q4',confidence:48.9}},
    sh_secondhand_monthly_contracts:{
      '2026-10':{period:'2026-10',value:24653,approx:false},
      '2026-11':{period:'2026-11',value:26499,approx:false},
    },
  }},
  housing_cycle:{cities:{
    上海:{series:[{period:'2026-10',yoy_pct:2.2,mom_3m_pct:1.31}]},
    香港:{series:[{period:'2026-10',yoy_pct:8.17,mom_3m_pct:-.28}]},
  }},
  hong_kong:{sales_count:rows(['2026-07',...months],[4268,3077,3259,3066],'secondary')},
};
const baseline = scoreCycle(seed);
assert.equal(baseline.total, 52);
assert.equal(baseline.stage, '局部修复');
assert.deepEqual(baseline.dimensions.map(d => d.points), [0,20,25,7]);
for (const dim of baseline.dimensions) {
  assert.equal(dim.items.reduce((n,i)=>n+i.max,0), 25);
  assert(dim.items.every(item => item.rule && item.evidence));
}
const input = JSON.parse(JSON.stringify(seed));
const score = () => scoreCycle(input).dimensions;
input.household_leverage.latest.broad_household_leverage_ratio_est = 60;
assert.equal(score()[0].items[0].points, 0);
input.household_leverage.latest.broad_household_leverage_ratio_est = 59.99;
for (const name of ['national','sh','bj']) {
  input.history[name].slice(-3).forEach((row,i) => row.loan_yoy = i-3);
}
assert.equal(score()[0].points, 25);
input.history.sh.at(-2).period = '2026-01';
assert.equal(score()[0].points, 20);
input.cross_validation_series.series.pku_ant_micro_business['2026-Q4'].confidence = 50;
assert.equal(score()[1].points,25);
input.history.gdp_nominal_yoy_ytd.at(-2).value = 0;
assert.equal(score()[2].items[0].points,5);
input.history.gdp_nominal_yoy_ytd.at(-1).value = 0;
input.indicators.core_cpi_yoy.value = 0;
input.indicators.ppi_yoy.status = 'NEED_WEB';
assert.equal(score()[2].points,0);
input.history.m2_yoy.at(-1).value = 8;
assert.equal(score()[3].items[2].points,5);
input.history.m2_yoy.at(-1).value = 7;
assert.equal(score()[3].items[2].points,2);
input.history.m2_yoy.at(-1).value = 6.99;
assert.equal(score()[3].items[2].points,0);
input.cross_validation_series.series.sh_secondhand_monthly_contracts['2026-11'].approx = true;
assert.equal(score()[3].items[3].points,0);
input.history.pessimism_quarterly.at(-1).value = 60;
input.history.national.at(-1).term_share = 70;
assert.deepEqual(score()[3].items.slice(0,2).map(item=>item.points),[5,5]);
input.housing_cycle.cities['香港'].series.at(-1).mom_3m_pct = 1;
input.hong_kong.sales_count.at(-1).secondary = 10000;
assert.deepEqual(score()[3].items.slice(-2).map(item=>item.points),[2,3]);
assert.equal(scoreCycle({}).total,0);
"""
        subprocess.run(['node', '-e', script], cwd=ROOT, check=True)

    def test_full_monthly_contracts_and_approximation(self):
        source = load('data/cross_validation_series.json')
        for city, approximate, values, threshold in [
            ('sh', {1, 2, 7}, [22800,11400,31216,28742,28023,25108,23100,23137,23581,24653,26499], 20000),
            ('hz', {5}, [6987,3370,9359,9967,9000,7711,7106,6725,6740,6997,7251], 7500),
        ]:
            rows = source['series'][f'{city}_secondhand_monthly_contracts']
            periods = [f'2026-{month:02d}' for month in range(1, 12)]
            self.assertTrue(all(period in rows for period in periods))
            rows = {period:rows[period] for period in periods}
            self.assertEqual([row['value'] for row in rows.values()], values)
            for month, (period, row) in enumerate(rows.items(), 1):
                self.assertEqual(row['period'], period)
                self.assertIs(row['approx'], month in approximate)
                self.assertEqual(row['reference_threshold'], threshold)
                self.assertIs(row['independently_verified'], False)

    def test_compound_library_preserves_reference_scope(self):
        rows = load('data/bellwether_compounds.json')['compounds']
        self.assertEqual(len({row['id'] for row in rows}), 9)
        self.assertEqual(sum(row['city'] == '上海' for row in rows), 5)
        self.assertEqual(sum(row['city'] == '杭州' for row in rows), 4)
        for row in rows:
            self.assertIn(row['tier'], {'刚需', '刚改', '品质改善'})
            self.assertIsInstance(row['reference_drawdown_pct'], (int,float))
            self.assertLess(row['reference_drawdown_pct'],0)
            self.assertEqual(len(row['historical_peak_range_wan']),2)
            self.assertGreaterEqual(row['historical_peak_range_wan'][1],row['historical_peak_range_wan'][0])
            first = row['monthly_transactions'][0]
            self.assertIsInstance(first['avg_price_wan'], (int,float))
            self.assertTrue(first.get('source'))
            if first.get('range_wan'):
                self.assertLessEqual(first['range_wan'][0], first['avg_price_wan'])
                self.assertLessEqual(first['avg_price_wan'], first['range_wan'][1])
        by_id={row['id']:row for row in rows}
        renheng=by_id['sh-renheng']
        self.assertEqual(renheng['name'],'仁恒河滨花园')
        self.assertEqual(renheng['built_years'],[2004,2006])
        self.assertEqual(renheng['households'],1740)
        self.assertEqual(renheng['greening_rate_pct'],68.5)
        self.assertEqual(renheng['floor_area_ratio'],2.69)
        reference=renheng['monthly_transactions'][0]
        self.assertEqual(reference['source_kind'],'fangjian')
        self.assertEqual(reference['observed_through'],'2026-11-29')
        self.assertEqual(reference['avg_price_cny_sqm'],95356)
        self.assertEqual(reference['half_year_change_pct'],-5.71)
        self.assertEqual(reference['heat_score'],309)
        for key, drawdown in [('sh-jingwei',-23),('sh-tangchen',-29),('sh-renheng',-27),('hz-feicuicheng',-36)]:
            self.assertEqual(by_id[key]['reference_drawdown_pct'],drawdown)

    def test_notes_and_local_payload_parity(self):
        docs = load('docs/dashboard_data.json')
        public = load('data/public_latest.json')
        for key in ['research_notes', 'bellwether_compounds', 'cross_validation_series']:
            self.assertEqual(docs[key], load(f'data/{key}.json'))
            self.assertEqual(public[key], docs[key])
        note = next(row for row in docs['research_notes']['notes'] if row['date']=='2026-12-10')
        self.assertEqual(note['date'], '2026-12-10')
        self.assertEqual(note['title'], '关于量化与体感的背离、经济传导链路及周期动量的思考')
        self.assertEqual(' → '.join(note['sections'][1]['chain']),
            '政府部门加杠杆/出口 → 企业营收利润双增 → 打工人收入增加、修复杠杆 → 居民信心修复、重启加杠杆 → 楼市进入新一轮上升周期')
        self.assertEqual(note['sections'][1]['emphasis'], '等右侧确定性')


if __name__ == '__main__':
    unittest.main()
