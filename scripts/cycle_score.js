// All scores are recalculated from the displayed payload at render time.
function scoreCycle(data) {
  const latest = rows => rows.at(-1);
  const period = row => row?.period ?? '缺值';
  const number = (value, digits = 2) => Number.isFinite(value) ? value.toFixed(digits) : '缺值';
  const percent = value => Number.isFinite(value) ? number(value) + '%' : '缺值';
  const month = value => Number(value?.slice(0, 4)) * 12 + Number(value?.slice(5, 7));
  function recent(rows, key, count, step = 1) {
    const window = rows.slice(-count);
    return window.length === count && window.every((row, i) =>
      Number.isFinite(row[key]) && (i === 0 || month(row.period) - month(window[i - 1].period) === step))
      ? window.map(row => row[key]) : [];
  }
  const trail = values => values.length ? values.map(percent).join(' → ') : '连续数据不足';
  const criterion = (label, max, points, rule, evidence) => ({label, max, points, rule, evidence});
  const binary = (label, max, met, rule, evidence) => criterion(label, max, met ? max : 0, rule, evidence);
  const dimension = (label, items) => ({
    label, items, max: 25, points: items.reduce((total, item) => total + item.points, 0),
  });
  const history = data.history ?? {};
  const cross = data.cross_validation_series?.series ?? {};
  const broad = data.household_leverage?.latest;
  const leverage = dimension('杠杆出清与修复', [
    binary('广义居民杠杆率', 10, Number.isFinite(broad?.broad_household_leverage_ratio_est) &&
      broad.broad_household_leverage_ratio_est < 60, '低于60%得10分',
    period(broad) + ' · ' + percent(broad?.broad_household_leverage_ratio_est)),
    ...[['全国', 'national'], ['上海', 'sh'], ['北京', 'bj']].map(([name, key]) => {
      const rows = history[key] ?? [], yoy = recent(rows, 'loan_yoy', 3);
      return binary(name + '住户贷款同比', 5, yoy.length === 3 && yoy[0] <= yoy[1] &&
        yoy[1] <= yoy[2] && yoy[2] > yoy[0],
      '最近连续3个月同比不下降，且末月高于首月，得5分',
      '截至' + period(latest(rows)) + ' · ' + trail(yoy));
    }),
  ]);
  const earnings = [['沪深300剔保险及非银', '000300', 'excluding_insurance_nonbank'],
    ['中证500全口径', '000905', 'full']].flatMap(([name, code, scope]) => {
    const row = latest(data.corporate_income?.indices?.[code]?.quarters ?? []);
    return [['营收', 'revenue_yoy_pct'], ['利润', 'profit_yoy_pct']].map(([metric, key]) => {
      const value = row?.result?.[scope]?.[key];
      return binary(name + metric, 5, value > 0, '最新累计同比大于0得5分', period(row) + ' · ' + percent(value));
    });
  });
  const confidence = latest(Object.values(cross.pku_ant_micro_business ?? {})
    .filter(row => Number.isFinite(row.confidence) || Number.isFinite(row.next_quarter_confidence))
    .sort((a, b) => a.period.localeCompare(b.period)));
  const confidenceValue = confidence?.confidence ?? confidence?.next_quarter_confidence;
  const profit = dimension('企业盈利传导', [...earnings,
    binary('小微信心', 5, confidenceValue >= 50, '最新调查信心达到50得5分',
      period(confidence) + ' · ' + number(confidenceValue, 1)),
  ]);

  const nominal = history.gdp_nominal_yoy_ytd ?? [], real = history.gdp_real_yoy_ytd ?? [];
  const realByPeriod = new Map(real.map(row => [row.period, row.value]));
  const gdp = nominal.map(row => ({
    period: row.period, nominal: row.value, real: realByPeriod.get(row.period),
    spread: Number.isFinite(row.value) && Number.isFinite(realByPeriod.get(row.period))
      ? row.value - realByPeriod.get(row.period) : null,
  }));
  const gdpLast = latest(gdp);
  const spreads = recent(gdp, 'spread', 2, 3);
  const inflation = dimension('通缩改善', [
    criterion('名义GDP与实际GDP', 10, gdpLast?.spread > 0 ? (spreads[0] > 0 ? 10 : 5) : 0,
      '最新同季名义累计同比高于实际得5分；连续两季同时满足得10分',
      period(gdpLast) + ' · ' + percent(gdpLast?.nominal) + ' / ' + percent(gdpLast?.real)),
    ...[['核心CPI', 'core_cpi_yoy', 8], ['PPI', 'ppi_yoy', 7]].map(([label, key, max]) => {
      const row = data.indicators?.[key];
      return binary(label, max, row?.status === 'OK' && row.value > 0, '最新同比大于0得' + max + '分',
        period(row) + ' · ' + percent(row?.value));
    }),
  ]);

  const pessimism = recent(history.pessimism_quarterly ?? [], 'value', 3, 3);
  const term = recent(history.national ?? [], 'term_share', 2);
  const money = latest(history.m2_yoy ?? []);
  const cityPrice = city => {
    const row = latest(data.housing_cycle?.cities?.[city]?.series ?? []);
    return binary(city + '价格', 3, row?.yoy_pct > 0 && row?.mom_3m_pct > 0,
      '最新同比和近3个月累计动量均为正得3分',
      period(row) + ' · 同比 ' + percent(row?.yoy_pct) + ' / 动量 ' + percent(row?.mom_3m_pct));
  };
  const shRows = Object.values(cross.sh_secondhand_monthly_contracts ?? {}).sort((a, b) => a.period.localeCompare(b.period));
  const shVolume = recent(shRows, 'value', 2);
  const hkRows = data.hong_kong?.sales_count ?? [];
  const hkVolume = recent(hkRows, 'secondary', 4);
  const hkMean = hkVolume.length === 4 ? (hkVolume[0] + hkVolume[1] + hkVolume[2]) / 3 : null;
  const demand = dimension('信心与右侧量价', [
    binary('居民悲观指数', 5, pessimism.length === 3 && pessimism[2] < pessimism[0],
      '近3个连续季度末值低于首值（斜率为负）得5分', trail(pessimism)),
    binary('全国住户定期占比', 5, term.length === 2 && term[1] < term[0],
      '最新月低于上月得5分', trail(term)),
    criterion('M2同比', 5, money?.value >= 8 ? 5 : money?.value >= 7 ? 2 : 0,
      '达到8%得5分，达到7%但低于8%得2分，低于7%得0分', period(money) + ' · ' + percent(money?.value)),
    binary('上海二手房网签', 2, shVolume.length === 2 && shVolume.every(value => value >= 20000) &&
      shRows.slice(-2).every(row => !row.approx),
    '最近连续两个月精确值均达到20,000套得2分',
    '截至' + period(latest(shRows)) + ' · ' + (shVolume.join(' → ') || '连续数据不足')),
    cityPrice('上海'),
    binary('香港二手成交量', 2, hkMean !== null && hkVolume[3] >= hkMean,
      '最新月二手成交宗数达到之前3个连续月的均值得2分',
      period(latest(hkRows)) + ' · ' + number(latest(hkRows)?.secondary, 0) + ' / 前3月均值 ' + number(hkMean, 0)),
    cityPrice('香港'),
  ]);
  const dimensions = [leverage, profit, inflation, demand];
  const total = dimensions.reduce((sum, row) => sum + row.points, 0);
  const stage = total >= 80 ? '多环节确认' : total >= 60 ? '修复扩散' : total >= 40 ? '局部修复' : '修复待确认';
  return {total, stage, dimensions};
}

if (typeof module !== 'undefined') module.exports = {scoreCycle};
