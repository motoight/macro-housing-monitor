#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Monthly public-data collector. Run: python3 fetch_monthly_chen_indicators.py
Dependencies already present on this host: requests, beautifulsoup4, openpyxl,
xlrd (legacy XLS), PyMuPDF (official survey PDF); Node optional
for Sina decompression (Tencent is fallback). No AkShare install/account access.
Never silently substitute stale cached values after network failure.
"""
import argparse, calendar, concurrent.futures as cf, csv, datetime as dt
import hashlib, io, json, math, os, re, shutil, subprocess, threading, time
from pathlib import Path
from urllib.parse import urljoin
from history_store import CIH_CITIES, CIH_URL, load_json, is_sealed_year, restore_households, update_history
import requests
from bs4 import BeautifulSoup

ROOT=Path(__file__).resolve().parents[1]
EM='https://datacenter-web.eastmoney.com/api/data/v1/get'
PBC='https://www.pbc.gov.cn'
NBS='https://www.stats.gov.cn'
# Sina K-line decoder from AkShare akshare/stock/cons.py (MIT license), vendored
# as data; evaluated by Node only. Source: https://github.com/akfamily/akshare
DECODER='\nfunction d(t) {\n            var e, n, i, o, r, a, s, l = (arguments,\n            864e5), c = 7657, u = [], h = [], d = ~(3 << 30), f = 1 << 30, p = [0, 3, 5, 6, 9, 10, 12, 15, 17, 18, 20, 23, 24, 27, 29, 30], g = Math, v = function() {\n                var l, c;\n                for (l = 0; 64 > l; l++)\n                    h[l] = g.pow(2, l),\n                    26 > l && (u[l] = m(l + 65),\n                    u[l + 26] = m(l + 97),\n                    10 > l && (u[l + 52] = m(l + 48)));\n                for (u.push("+", "/"),\n                u = u.join(""),\n                n = t.split(""),\n                i = n.length,\n                l = 0; i > l; l++)\n                    n[l] = u.indexOf(n[l]);\n                return o = {},\n                e = a = 0,\n                r = {},\n                c = N([12, 6]),\n                s = 63 ^ c[1],\n                {\n                    _1479: M,\n                    _136: A,\n                    _200: k,\n                    _139: O,\n                    _197: _mi_run,\n                    _3466: _k2_run\n                }["_" + c[0]] || function() {\n                    return []\n                }\n            }, m = String.fromCharCode, b = function(t) {\n                return t === {}._\n            }, y = function() {\n                var t, e;\n                for (t = _(),\n                e = 1; ; ) {\n                    if (!_())\n                        return e * (2 * t - 1);\n                    e++\n                }\n            }, _ = function() {\n                var t;\n                return e >= i ? 0 : (t = n[e] & 1 << a,\n                a++,\n                a >= 6 && (a -= 6,\n                e++),\n                !!t)\n            }, N = function(t, o, r) {\n                var s, l, c, u, d;\n                for (l = [],\n                c = 0,\n                o || (o = []),\n                r || (r = []),\n                s = 0; s < t.length; s++)\n                    if (u = t[s],\n                    c = 0,\n                    u) {\n                        if (e >= i)\n                            return l;\n                        if (t[s] <= 0)\n                            c = 0;\n                        else if (t[s] <= 30) {\n                            for (; d = 6 - a,\n                            d = u > d ? d : u,\n                            c |= (n[e] >> a & (1 << d) - 1) << t[s] - u,\n                            a += d,\n                            a >= 6 && (a -= 6,\n                            e++),\n                            u -= d,\n                            !(0 >= u); )\n                                ;\n                            o[s] && c >= h[t[s] - 1] && (c -= h[t[s]])\n                        } else\n                            c = N([30, t[s] - 30], [0, o[s]]),\n                            r[s] || (c = c[0] + c[1] * h[30]);\n                        l[s] = c\n                    } else\n                        l[s] = 0;\n                return l\n            }, x = function() {\n                var t;\n                return t = N([3])[0],\n                1 == t ? (o.d = N([18], [1])[0],\n                t = 0) : t || (t = N([6])[0]),\n                t\n            }, w = function(t) {\n                var e, n, i;\n                for (t > 1 && (e = 0),\n                e = 0; t > e; e++)\n                    o.d++,\n                    i = o.d % 7,\n                    (3 == i || 4 == i) && (o.d += 5 - i);\n                return n = new Date,\n                n.setTime((c + o.d) * l),\n                n\n            }, S = function(t) {\n                var e, n, i;\n                for (i = o.wd || 62,\n                e = 0; t > e; e++)\n                    do\n                        o.d++;\n                    while (!(i & 1 << (o.d % 7 + 10) % 7));\n                return n = new Date,\n                n.setTime((c + o.d) * l),\n                n\n            }, T = function(t) {\n                var e, n, i;\n                return t ? 0 > t ? (e = T(-t),\n                [-e[0], -e[1]]) : (e = t % 3,\n                n = (t - e) / 3,\n                i = [n, n],\n                e && i[e - 1]++,\n                i) : [0, 0]\n            }, C = function(t, e, n) {\n                var i, o, r;\n                for (o = "number" == typeof e ? T(e) : e,\n                r = T(n),\n                i = [r[0] - o[0], r[1] - o[1]],\n                o = 1; i[0] < i[1]; )\n                    o *= 5,\n                    i[1]--;\n                for (; i[1] < i[0]; )\n                    o *= 2,\n                    i[0]--;\n                if (o > 1 && (t *= o),\n                i = i[0],\n                t = _decnum(t),\n                0 > i) {\n                    for (; t.length + i <= 0; )\n                        t = "0" + t;\n                    return i += t.length,\n                    o = t.substr(0, i) - 0,\n                    void 0 === n ? o + "." + t.substr(i) - 0 : (r = t.charAt(i) - 0,\n                    r > 5 ? o++ : 5 == r && (t.substr(i + 1) - 0 > 0 ? o++ : o += 1 & o),\n                    o)\n                }\n                for (; i > 0; i--)\n                    t += "0";\n                return t - 0\n            }, k = function() {\n                var t, n, r, a, l;\n                if (s >= 1)\n                    return [];\n                for (o.d = N([18], [1])[0] - 1,\n                r = N([3, 3, 30, 6]),\n                o.p = r[0],\n                o.ld = r[1],\n                o.cd = r[2],\n                o.c = r[3],\n                o.m = g.pow(10, o.p),\n                o.pc = o.cd / o.m,\n                n = [],\n                t = 0; a = {\n                    d: 1\n                },\n                _() && (r = N([3])[0],\n                0 == r ? a.d = N([6])[0] : 1 == r ? (o.d = N([18])[0],\n                a.d = 0) : a.d = r),\n                l = {\n                    date: w(a.d)\n                },\n                _() && (o.ld += y()),\n                r = N([3 * o.ld], [1]),\n                o.cd += r[0],\n                l.close = o.cd / o.m,\n                n.push(l),\n                !(e >= i) && (e != i - 1 || 63 & (o.c ^ t + 1)); t++)\n                    ;\n                return n[0].prevclose = o.pc,\n                n\n            }, A = function() {\n                var t, n, r, a, l, c, u, h, d, f, p;\n                if (s > 2)\n                    return [];\n                for (u = [],\n                d = {\n                    v: "volume",\n                    p: "price",\n                    a: "avg_price"\n                },\n                o.d = N([18], [1])[0] - 1,\n                h = {\n                    date: w(1)\n                },\n                r = N(1 > s ? [3, 3, 4, 1, 1, 1, 5] : [4, 4, 4, 1, 1, 1, 3]),\n                t = 0; 7 > t; t++)\n                    o[["la", "lp", "lv", "tv", "rv", "zv", "pp"][t]] = r[t];\n                for (o.m = g.pow(10, o.pp),\n                s >= 1 ? (r = N([3, 3]),\n                o.c = r[0],\n                r = r[1]) : (r = 5,\n                o.c = 2),\n                o.pc = N([6 * r])[0],\n                h.pc = o.pc / o.m,\n                o.cp = o.pc,\n                o.da = 0,\n                o.sa = o.sv = 0,\n                t = 0; !(e >= i) && (e != i - 1 || 7 & (o.c ^ t)); t++) {\n                    for (l = {},\n                    a = {},\n                    f = o.tv ? _() : 1,\n                    n = 0; 3 > n; n++)\n                        if (p = ["v", "p", "a"][n],\n                        (f ? _() : 0) && (r = y(),\n                        o["l" + p] += r),\n                        c = "v" == p && o.rv ? _() : 1,\n                        r = N([3 * o["l" + p] + ("v" == p ? 7 * c : 0)], [!!n])[0] * (c ? 1 : 100),\n                        a[p] = r,\n                        "v" == p) {\n                            if (!(l[d[p]] = r) && (s > 1 || 241 > t) && (o.zv ? !_() : 1)) {\n                                a.p = 0;\n                                break\n                            }\n                        } else\n                            "a" == p && (o.da = (1 > s ? 0 : o.da) + a.a);\n                    o.sv += a.v,\n                    l[d.p] = (o.cp += a.p) / o.m,\n                    o.sa += a.v * o.cp,\n                    l[d.a] = b(a.a) ? t ? u[t - 1][d.a] : l[d.p] : o.sv ? ((g.floor((o.sa * (2e3 / o.m) + o.sv) / o.sv) >> 1) + o.da) / 1e3 : l[d.p] + o.da / 1e3,\n                    u.push(l)\n                }\n                return u[0].date = h.date,\n                u[0].prevclose = h.pc,\n                u\n            }, M = function() {\n                var t, e, n, i, r, a, l;\n                if (s >= 1)\n                    return [];\n                for (o.lv = 0,\n                o.ld = 0,\n                o.cd = 0,\n                o.cv = [0, 0],\n                o.p = N([6])[0],\n                o.d = N([18], [1])[0] - 1,\n                o.m = g.pow(10, o.p),\n                r = N([3, 3]),\n                o.md = r[0],\n                o.mv = r[1],\n                t = []; r = N([6]),\n                r.length; ) {\n                    if (n = {\n                        c: r[0]\n                    },\n                    i = {},\n                    n.d = 1,\n                    32 & n.c)\n                        for (; ; ) {\n                            if (r = N([6])[0],\n                            63 == (16 | r)) {\n                                l = 16 & r ? "x" : "u",\n                                r = N([3, 3]),\n                                n[l + "_d"] = r[0] + o.md,\n                                n[l + "_v"] = r[1] + o.mv;\n                                break\n                            }\n                            if (32 & r) {\n                                a = 8 & r ? "d" : "v",\n                                l = 16 & r ? "x" : "u",\n                                n[l + "_" + a] = (7 & r) + o["m" + a];\n                                break\n                            }\n                            if (a = 15 & r,\n                            0 == a ? n.d = N([6])[0] : 1 == a ? (o.d = a = N([18])[0],\n                            n.d = 0) : n.d = a,\n                            !(16 & r))\n                                break\n                        }\n                    i.date = w(n.d);\n                    for (a in {\n                        v: 0,\n                        d: 0\n                    })\n                        b(n["x_" + a]) || (o["l" + a] = n["x_" + a]),\n                        b(n["u_" + a]) && (n["u_" + a] = o["l" + a]);\n                    for (n.l_l = [n.u_d, n.u_d, n.u_d, n.u_d, n.u_v],\n                    l = p[15 & n.c],\n                    1 & n.u_v && (l = 31 - l),\n                    16 & n.c && (n.l_l[4] += 2),\n                    e = 0; 5 > e; e++)\n                        l & 1 << 4 - e && n.l_l[e]++,\n                        n.l_l[e] *= 3;\n                    n.d_v = N(n.l_l, [1, 0, 0, 1, 1], [0, 0, 0, 0, 1]),\n                    a = o.cd + n.d_v[0],\n                    i.open = a / o.m,\n                    i.high = (a + n.d_v[1]) / o.m,\n                    i.low = (a - n.d_v[2]) / o.m,\n                    i.close = (a + n.d_v[3]) / o.m,\n                    r = n.d_v[4],\n                    "number" == typeof r && (r = [r, r >= 0 ? 0 : -1]),\n                    o.cd = a + n.d_v[3],\n                    l = o.cv[0] + r[0],\n                    o.cv = [l & d, o.cv[1] + r[1] + !!((o.cv[0] & d) + (r[0] & d) & f)],\n                    i.volume = (o.cv[0] & f - 1) + o.cv[1] * f,\n                    t.push(i)\n                }\n                return t\n            }, O = function() {\n                var t, e, n, i;\n                if (s > 1)\n                    return [];\n                for (o.l = 0,\n                i = -1,\n                o.d = N([18])[0] - 1,\n                n = N([18])[0]; o.d < n; )\n                    e = w(1),\n                    0 >= i ? (_() && (o.l += y()),\n                    i = N([3 * o.l], [0])[0] + 1,\n                    t || (t = [e],\n                    i--)) : t.push(e),\n                    i--;\n                return t\n            };\n            return _mi_run = function() {\n                var t, n, r, a;\n                if (s >= 1)\n                    return [];\n                for (o.f = N([6])[0],\n                o.c = N([6])[0],\n                r = [],\n                o.dv = [],\n                o.dl = [],\n                t = 0; t < o.f; t++)\n                    o.dv[t] = 0,\n                    o.dl[t] = 0;\n                for (t = 0; !(e >= i) && (e != i - 1 || 7 & (o.c ^ t)); t++) {\n                    for (a = [],\n                    n = 0; n < o.f; n++)\n                        _() && (o.dl[n] += y()),\n                        o.dv[n] += N([3 * o.dl[n]], [1])[0],\n                        a[n] = o.dv[n];\n                    r.push(a)\n                }\n                return r\n            }\n            ,\n            _k2_run = function() {\n                if (o = {\n                    b_avp: 1,\n                    b_ph: 0,\n                    b_phx: 0,\n                    b_sep: 0,\n                    p_p: 6,\n                    p_v: 0,\n                    p_a: 0,\n                    p_e: 0,\n                    p_t: 0,\n                    l_o: 3,\n                    l_h: 3,\n                    l_l: 3,\n                    l_c: 3,\n                    l_v: 5,\n                    l_a: 5,\n                    l_e: 3,\n                    l_t: 0,\n                    u_p: 0,\n                    u_v: 0,\n                    u_a: 0,\n                    wd: 62,\n                    d: 0\n                },\n                s > 0)\n                    return [];\n                var t, n, r, a, l, c, u;\n                for (t = []; ; ) {\n                    if (e >= i)\n                        return void 0;\n                    if (r = {\n                        d: 1,\n                        c: 0\n                    },\n                    _())\n                        if (_()) {\n                            if (_()) {\n                                for (r.c++,\n                                r.a = o.b_avp,\n                                _() && (o.b_avp ^= _(),\n                                o.b_ph ^= _(),\n                                o.b_phx ^= _(),\n                                r.s = o.b_sep,\n                                o.b_sep ^= _(),\n                                _() && (o.wd = N([7])[0]),\n                                r.s ^ o.b_sep && (r.s ? o.u_p = o.u_c : o.u_o = o.u_h = o.u_l = o.u_c = o.u_p)),\n                                c = 0; c < 3 + 2 * o.b_ph; c++)\n                                    if (_() && (l = "pvaet".charAt(c),\n                                    a = o["p_" + l],\n                                    o["p_" + l] += y(),\n                                    o["u_" + l] = C(o["u_" + l], a, o["p_" + l]) - 0,\n                                    o.b_sep && !c))\n                                        for (u = 0; 4 > u; u++)\n                                            l = "ohlc".charAt(u),\n                                            o["u_" + l] = C(o["u_" + l], a, o.p_p) - 0;\n                                !o.b_avp && r.a && (o.u_a = C(n && n.amount || 0, 0, o.p_a))\n                            }\n                            if (_())\n                                for (r.c++,\n                                c = 0; c < 7 + o.b_ph + o.b_phx; c++)\n                                    _() && (6 == c ? r.d = x() : o["l_" + "ohlcva*et".charAt(c)] += y());\n                            if (_() && (r.c++,\n                            l = o.l_o + (_() && y()),\n                            a = N([3 * l], [1])[0],\n                            r.p = o.b_sep ? o.u_c + a : o.u_p += a),\n                            !r.c)\n                                break\n                        } else\n                            _() ? _() ? _() ? r.d = x() : o.l_v += y() : o.b_ph && _() ? o["l_" + "et".charAt(o.b_phx && _())] += y() : o.l_a += y() : o["l_" + "ohlc".charAt(N([2])[0])] += y();\n                    for (c = 0; c < 6 + o.b_ph + o.b_phx; c++)\n                        u = "ohlcvaet".charAt(c),\n                        a = (o.b_sep ? 191 : 185) >> c & 1,\n                        r["v_" + u] = N([3 * o["l_" + u]], [a])[0];\n                    n = {\n                        date: S(r.d)\n                    },\n                    r.p && (n.prevclose = C(r.p, o.p_p)),\n                    o.b_sep ? (n.open = C(o.u_o += r.v_o, o.p_p),\n                    n.high = C(o.u_h += r.v_h, o.p_p),\n                    n.low = C(o.u_l += r.v_l, o.p_p),\n                    n.close = C(o.u_c += r.v_c, o.p_p)) : (r.o = o.u_p + r.v_o,\n                    n.open = C(r.o, o.p_p),\n                    n.high = C(r.o + r.v_h, o.p_p),\n                    n.low = C(r.o - r.v_l, o.p_p),\n                    n.close = C(o.u_p = r.o + r.v_c, o.p_p)),\n                    n.volume = C(o.u_v += r.v_v, o.p_v),\n                    o.b_avp ? (a = T(o.p_p),\n                    l = T(o.p_v),\n                    n.amount = C(C(Math.floor((o.b_sep ? (o.u_o + o.u_h + o.u_l + o.u_c) / 4 : r.o + (r.v_h - r.v_l + r.v_c) / 4) * o.u_v + .5), [a[0] + l[0], a[1] + l[1]], o.p_a) + r.v_a, o.p_a)) : (o.u_a += r.v_a,\n                    n.amount = C(o.u_a, o.p_a)),\n                    o.b_ph && (n.postVol = C(r.v_e, o.p_e),\n                    n.postAmt = C(Math.floor(n.postVol * n.close + (o.b_phx ? C(r.v_t, o.p_t) : 0) + .5), 0)),\n                    t.push(n)\n                }\n                return t\n            }\n            ,\n            _decnum = function(t) {\n                var e, n, i;\n                if (t = (t || 0).toString(),\n                i = [],\n                n = t.toLowerCase().indexOf("e"),\n                n > 0) {\n                    for (e = t.substr(n + 1) - 0; e >= 0; e--)\n                        i.push(Math.floor(e * Math.pow(10, -e) + .5) - 0);\n                    return i.join("")\n                }\n                return t\n            }\n            ,\n            v()()\n        }\n        ;\n'


def number(value):
 if value is None:return None
 s=str(value).strip().replace(',','').replace('，','').replace('−','-')
 if s in ['', '--','—','nan','None','N/A','…']:return None
 try:
  v=float(s);return v if math.isfinite(v) else None
 except (ValueError,TypeError):return None

def compact(text):return re.sub(r'\s+','',str(text)).replace('（','(').replace('）',')')
def month_shift(period,n):
 y,m=map(int,period[:7].split('-'));z=y*12+m-1+n
 return '%04d-%02d'%(z//12,z%12+1)

def parse_cih_esf_html(html):
 """Extract only published observations from CIH's JSON-valued script."""
 match=re.search(r'window\.__INITIAL_STATE__\s*=\s*(?=\{)',html)
 if not match:raise ValueError('中指网页缺少内嵌指数数据')
 state,_=json.JSONDecoder().raw_decode(html,match.end())
 data=state['data']

 def month(raw):
  parts=re.fullmatch(r'(\d{4})(?:[-.]|年)(0?[1-9]|1[0-2])月?',str(raw))
  if not parts:raise ValueError(f'中指月份格式异常：{raw}')
  return f'{parts[1]}-{int(parts[2]):02d}'

 def observation(row):
  values={}
  for field in ('average','median','averageHuanBi','averageTongBi'):
   raw=row[field]
   value=number(raw) if not isinstance(raw,bool) else None
   if value is None or not math.isfinite(value) or (field in ('average','median') and value<=0):
    raise ValueError(f'中指指标字段无效：{field}')
   values[field]=value
  return {'period':month(row['date']),**values}

 period=month(data['topInfoDate'])
 national=sorted(map(observation,data['chartData']),key=lambda row:row['period'])
 expected=[month_shift(period,offset) for offset in range(-11,1)]
 if [row['period'] for row in national]!=expected:
  raise ValueError('中指全国序列没有连续覆盖最新12个月')
 cities={}
 for row in data['cityIndexInfo']:
  city=str(row['city']).strip().removesuffix('市')
  if city not in CIH_CITIES:continue
  record=observation(row)
  if city in cities or record['period']!=period:
   raise ValueError(f'中指城市当期记录重复或错期：{city}')
  cities[city]=record
 if set(cities)!=set(CIH_CITIES):
  raise ValueError('中指城市缺失：'+ '、'.join(city for city in CIH_CITIES if city not in cities))
 return {'status':'OK','source':CIH_URL,'period':period,'national':national,'cities':cities}


def html_tables(content):
 """Expand rowspan/colspan to preserve PBOC year/month column alignment."""
 soup=BeautifulSoup(content,'html.parser');tables=[]
 for table in soup.find_all('table'):
  grid={};rows=[]
  for ri,tr in enumerate(table.find_all('tr')):
   ci=0
   for cell in tr.find_all(['td','th'],recursive=False):
    while (ri,ci) in grid:ci+=1
    value=cell.get_text(' ',strip=True)
    for a in range(int(cell.get('rowspan',1))):
     for b in range(int(cell.get('colspan',1))):grid[(ri+a,ci+b)]=value
    ci+=int(cell.get('colspan',1))
  if grid:
   width=max(c for r,c in grid)+1;height=max(r for r,c in grid)+1
   rows=[[grid.get((r,c),'') for c in range(width)] for r in range(height)]
   tables.append(rows)
 return tables

def parse_credit_table(rows):
 header=next(r for r in rows if sum(bool(re.fullmatch(r'\d{4}\.\d{1,2}',str(c).strip())) for c in r)>=2)
 cols={i:'%04d-%02d'%tuple(map(int,c.split('.'))) for i,c in enumerate(header) if re.fullmatch(r'\d{4}\.\d{1,2}',str(c).strip())}
 out={};scope=None
 for row in rows:
  if not row:continue
  label=compact(row[0]);field=None
  if '住户存款' in label:field='deposit';scope='deposit'
  elif '非金融企业存款' in label or '机关团体存款' in label:scope=None
  elif '住户贷款' in label:field='loans';scope='loans'
  elif '企(事)业' in label or '非金融企业及' in label:scope=None
  elif scope=='deposit' and '定期' in label:field='term'
  elif scope=='deposit' and '活期' in label:field='demand'
  elif scope=='loans' and '中长期' in label:field='mlt'
  elif scope=='loans' and '短期贷款' in label:field='short'
  if field:
   for i,period in cols.items():
    v=number(row[i]) if i<len(row) else None
    if v is not None:out.setdefault(period,{})[field]=v
 return {k:v for k,v in out.items() if 'deposit' in v and 'loans' in v}

def household_ratio(balances,gdp_yi,balance_period,gdp_period):
 if balance_period!=gdp_period or not gdp_yi or any(balances.get(k) is None for k in ['deposit','loans']):return None
 net=balances['deposit']-balances['loans']
 return {'net_deposits_trillion':net/10000,'nominal_gdp_trillion':gdp_yi/10000,'ratio':net/gdp_yi,'ratio_pct':net/gdp_yi*100,'balance_period':balance_period,'gdp_period':gdp_period}

def market_snapshot(rows,asof):
 seen={r['date'][:10]:r for r in rows if r['date'][:10]<=asof and number(r.get('close')) is not None}
 s=[seen[k] for k in sorted(seen)]
 if len(s)<60:raise ValueError('Fewer than 60 valid daily closes')
 last=s[-1];ma=sum(float(r['close']) for r in s[-60:])/60;bias=(float(last['close'])/ma-1)*100
 return {'date':last['date'][:10],'close':float(last['close']),'ma60':ma,'bias60_pct':bias,'effective_ma60_state':'ABOVE' if bias>2.5 else 'BELOW' if bias< -2.5 else 'BAND','effective_threshold_pct':2.5,'observations':len(s),'formula':'MA60 includes latest completed close; signal for next trading session; price index unadjusted'}

def switch_action(bias,m2,state):
 if bias is None or m2 is None:return {'value':None,'state':'UNKNOWN','reason':'Missing market or M2 data'}
 lower=-1.5 if m2<8 else -2.5
 if bias<lower:new='DEFENSIVE';action='DEFEND'
 elif bias>2.5:new='LONG';action='RESTORE_LONG'
 else:new=state or 'UNKNOWN';action='HOLD_PREVIOUS_STATE'
 return {'value':new if new!='UNKNOWN' else None,'state':new,'action':action,'defense_threshold_pct':lower,'restore_threshold_pct':2.5,'m2_yoy_pct':m2,'bias60_pct':bias}

def chained_drawdown(rows):
 s=sorted((r for r in rows if r['period']>='2020-12'),key=lambda x:x['period'])
 if not s or s[0]['period']>'2021-01':return None
 levels=[];level=100.;previous=None
 for r in s:
  if previous and month_shift(previous,1)!=r['period']:return None
  v=number(r.get('mom_index'))
  if v is None or v<=0:return None
  if previous:level*=v/100
  levels.append((r['period'],level));previous=r['period']
 peaks=[x for x in levels if x[0][:4]=='2021']
 if not peaks:return None
 peak=max(peaks,key=lambda x:x[1])
 return {'drawdown_pct':(levels[-1][1]/peak[1]-1)*100,'peak_period':peak[0],'latest_period':levels[-1][0],'method':'Monthly chain link of SECOND_HOUSE_SEQUENTIAL /100, rounded published indices; compared with max 2021 month, never divide different base-year indices'}

def parse_tsf_table(table,kind,cutmonth):
 if kind=='flow':
  columns=next((r for r in table if any(compact(c)=='社会融资规模增量' for c in r)),None)
  if columns:
   col=next(i for i,c in enumerate(columns) if compact(c)=='社会融资规模增量')
   months={}
   for row in table:
    if row and re.fullmatch(r'\d{4}\.\d{1,2}',row[0]):
     period='%04d-%02d'%tuple(map(int,row[0].split('.')))
     if period<=cutmonth and col<len(row) and number(row[col]) is not None:months[period]={'value':number(row[col]),'growth':None}
   if months:return months
 header=next((r for r in table if any(re.fullmatch(r'\d{4}\.\d{1,2}',c) for c in r)),None)
 prefix='社会融资规模存量' if kind=='stock' else '社会融资规模增量'
 row=next((r for r in table if r and compact(r[0]).startswith(prefix) and any(number(c) is not None for c in r[1:])),None)
 if not header or not row:return {}
 months={}
 for i,c in enumerate(header):
  if re.fullmatch(r'\d{4}\.\d{1,2}',c):
   period='%04d-%02d'%tuple(map(int,c.split('.')))
   if period<=cutmonth and period not in months and i<len(row) and number(row[i]) is not None:
    months[period]={'value':number(row[i]),'growth':number(row[i+1]) if kind=='stock' and i+1<len(row) else None}
 return months

def scoped_city_values(rows, value_col, label_col=0, change_col=None):
 """Read household-only sections; corporate and foreign-currency blocks are excluded by caller."""
 result={};section=None
 for row in rows:
  if len(row)<=label_col:continue
  label=compact(row[label_col]);key=None
  if '住户存款' in label:section='deposit';key='deposit'
  elif '住户贷款' in label:section='loans';key='loans'
  elif re.search(r'(非金融|企.*业|机关|境外|各项贷款|各项存款)',label):section=None
  elif section=='deposit' and '活期存款' in label:key='demand'
  elif section=='deposit' and '定期及其他存款' in label:key='term'
  elif section=='loans' and '中长期贷款' in label:key='mlt'
  if key:
   result[key]=number(row[value_col]) if len(row)>value_col else None
   if change_col is not None:result[key+'_ytd']=number(row[change_col]) if len(row)>change_col else None
 if result.get('deposit') is not None and result.get('demand') is not None and result.get('term') is not None:
  if not math.isclose(result['deposit'],result['demand']+result['term'],abs_tol=.02):raise ValueError('Household demand + term does not reconcile')
 return result

def parse_shanghai_rows(rows,period):
 title=next((i for i,r in enumerate(rows) if any(re.search(r'上海市?中外资金融机构本外币信贷收支表',compact(x)) for x in r)),None)
 if title is None:raise ValueError('Missing Shanghai RMB+FX table title')
 block=[]
 for row in rows[title:]:
  if block and any(re.search(r'上海市?中外资金融机构人民币信贷收支表',compact(x)) for x in row):break
  block.append(row[:6])
 header=' '.join(str(x) for r in block[:4] for x in r if x is not None)
 if '亿元人民币' not in compact(header):raise ValueError('Shanghai unit not verified')
 y,m=map(int,period.split('-'));verified=False
 if re.search(str(y)+r'年',header) and re.search(r'(?<!\d)'+str(m)+r'月',header):verified=True
 # Older XLSX uses an unformatted Excel date serial in its report header.
 if not verified:
  from openpyxl.utils.datetime import from_excel
  for r in block[:3]:
   for x in r:
    if isinstance(x,(int,float)) and 30000<x<80000:
     if from_excel(x).strftime('%Y-%m')==period:verified=True
 if not verified:raise ValueError('Shanghai workbook month does not match report title')
 return {**scoped_city_values(block,1,0,2),**scoped_city_values(block,4,3,5)}

def parse_beijing_rows(rows,period):
 head=' '.join(str(x) for r in rows[:3] for x in r if x is not None)
 if '本外币' not in compact(head) or '亿元人民币' not in compact(head):raise ValueError('Beijing table scope/unit not verified')
 if any('月末余额' in compact(x) for r in rows[:4] for x in r):
  y,m=map(int,period.split('-'))
  if not re.search(str(y)+r'年0?'+str(m)+r'月',compact(head)):raise ValueError('Beijing single-month header mismatch')
  return scoped_city_values(rows,1,change_col=2)
 header=next((r for r in rows[:8] if len(r)>=13 and compact(r[0])=='项目'),None)
 if header is None:raise ValueError('Beijing 12-month header not found')
 year=int(period[:4]);month=int(period[5:7])
 # 2026.10 is stored numerically as 2026.1: validate all twelve positions,
 # then use the column position; converting that float to a date loses October.
 if not all(number(header[i]) is not None and math.isclose(number(header[i]),float('%d.%02d'%(year,i)),abs_tol=1e-8) for i in range(1,13)):raise ValueError('Beijing month columns/year not recognized')
 result=scoped_city_values(rows,month)
 if result.get('deposit') is None and result.get('loans') is None:raise ValueError('Requested Beijing month has no observations')
 return result

def read_city_workbook(content,city,period):
 if content.startswith(b'PK'):
  import openpyxl
  book=openpyxl.load_workbook(io.BytesIO(content),read_only=True,data_only=True)
  try:
   sheets=[(s.title,list(s.iter_rows(min_row=1,max_row=min(s.max_row,70),max_col=min(s.max_column,16 if city=='bj' else 6),values_only=True))) for s in book if city=='sh' or '本外币' in s.title]
  finally:book.close()
 else:
  import xlrd
  book=xlrd.open_workbook(file_contents=content)
  sheets=[(s.name,[s.row_values(i) for i in range(s.nrows)]) for s in book.sheets()]
 if city=='sh':return parse_shanghai_rows(sheets[0][1],period)
 sheet=next((rows for title,rows in sheets if '本外币' in title or any('本外币' in compact(v) for r in rows[:3] for v in r)),None)
 if sheet is None:raise ValueError('Beijing RMB+FX worksheet not found')
 return parse_beijing_rows(sheet,period)

def aligned_city_yoy(current,prior,period,prior_period):
 if prior_period!='%04d-%s'%(int(period[:4])-1,period[5:7]):return None
 return (current/prior-1)*100 if current is not None and prior not in [None,0] else None

def parse_shenzhen_report(text,period):
 text=compact(text);out={}
 # Increment is YTD only when explicitly introduced by 前N个月人民币…
 dep=re.search(r'前[^。；;]{1,12}人民币存款(?:增加|减少)[^。]*。([^。]*)',text)
 loan=re.search(r'前[^。；;]{1,12}人民币贷款(?:增加|减少)[^。]*。([^。]*)',text)
 for key,part,pat in [('deposits_ytd_change',dep,r'住户存款(增加|减少)([\d,.]+)亿元'),('loans_ytd_change',loan,r'住户(?:部门)?贷款(增加|减少)([\d,.]+)亿元'),('mlt_loans_ytd_change',loan,r'中长期贷款(增加|减少)([\d,.]+)亿元')]:
  segment=part.group(1).split('非金融')[0] if part else ''
  match=re.search(pat,segment)
  out[key]=(1 if match.group(1)=='增加' else -1)*number(match.group(2)) if match else None
 return out

def parse_depositor_survey(text):
 text=compact(text).replace('％','%');out={}
 house=re.search(r'对下季(?:度)?房价[，,:：]?(.+?)(?:四[、.]|消费、储蓄|倾向于)',text)
 block=house.group(1) if house else ''
 for key,word in [('survey_house_price_up','上涨'),('survey_house_price_down','下降')]:
  m=re.search(r'([\d.]+)%的居民预期[“"‘]?'+word,block);out[key]=float(m.group(1)) if m else None
 purchase=re.search(r'(?:未来三个月|未来3个月)(?:准备增加支出|准备增加.*?支出)',text)
 tail=text[purchase.start():] if purchase else ''
 m=re.search(r'购房[（(：:]([\d.]+)%',tail)
 out['survey_home_purchase_intent']=float(m.group(1)) if m else None
 m=re.search(r'倾向于[“"‘]?更多储蓄[”"’]?的居民占([\d.]+)%',text)
 out['survey_more_saving_intent']=float(m.group(1)) if m else None
 for value in out.values():
  if value is not None and not 0<=value<=100:raise ValueError('Survey percentage outside [0,100]')
 return out

class Collector:
 def __init__(self,asof,incremental=True,history_path=None):
  self.incremental=incremental;self.history_path=Path(history_path) if history_path else (ROOT/'macro_dashboard_repo' if (ROOT/'macro_dashboard_repo/data/history').exists() else ROOT)/'data/history/indicators_history.json';self.history=load_json(self.history_path,{});self.reused_years=[];self.fetched_years=[]
  self.asof=asof;self.cutmonth=asof[:7];self.today=dt.datetime.now(dt.timezone.utc).isoformat()
  self.cache=ROOT/'data/monthly_chen_raw'/dt.datetime.now().strftime('%Y%m%d_%H%M%S')
  self.cache.mkdir(parents=True,exist_ok=True);self.lock=threading.Lock();self.probes=[];self.indicators={};self.series={};self.internal={};self.response_cache={}
 def get(self,key,url,params=None):
  cache_key=(url,json.dumps(params,sort_keys=True))
  if cache_key in self.response_cache:return self.response_cache[cache_key]
  last=None
  for direct in [True,False]:
   start=time.monotonic();rec={'key':key,'url':url,'route':'direct' if direct else 'environment','retrieved_at':self.today}
   try:
    sess=requests.Session();sess.trust_env=not direct
    r=sess.get(url,params=params,headers={'User-Agent':'Mozilla/5.0','Referer':'https://data.eastmoney.com/'},timeout=(4,12));r.raise_for_status()
    filename=re.sub(r'[^A-Za-z0-9_.-]','_',key)+'_'+hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]+('_direct' if direct else '_env')+'.raw'
    path=self.cache/filename;path.write_bytes(r.content)
    rec.update(status='OK',http_status=r.status_code,url=r.url,raw_file=str(path),bytes=len(r.content),sha256=hashlib.sha256(r.content).hexdigest())
    self.response_cache[cache_key]=r
    return r
   except Exception as e:last=e;rec.update(status='ERROR',error=str(e)[:300])
   finally:
    rec['seconds']=round(time.monotonic()-start,3)
    with self.lock:self.probes.append(rec)
  raise last
 def em(self,key,report,sort='REPORT_DATE',filter_=None,size=2000,all_pages=True):
  params={'reportName':report,'columns':'ALL','pageSize':size,'pageNumber':1,'sortColumns':sort,'sortTypes':','.join(['-1']*len(sort.split(',')))}
  if filter_:params['filter']=filter_
  r=self.get(key,EM,params);j=r.json();res=j.get('result') or {};data=res.get('data') or []
  if not data:raise ValueError('Empty report: '+str(j.get('message')))
  for page in range(2,(min(int(res.get('pages',1)),20)+1) if all_pages else 2):
   params['pageNumber']=page;data.extend(self.get(key+'_'+str(page),EM,params).json()['result']['data'])
  def dateval(row):return str(row.get(sort.split(',')[0],''))[:10]
  return [r for r in data if dateval(r)<=self.asof]
 def add(self,key,value,period,source,unit='',status=None,reason='',method='auto_api',**extra):
  if isinstance(value,float) and not math.isfinite(value):value=None
  rec={'value':value,'period':period,'source':source,'status':status or ('OK' if value is not None else 'NEED_WEB'),'unit':unit,'reason':reason,'collection_method':method,'retrieved_at':self.today,**extra}
  with self.lock:self.indicators[key]=rec
 def fail(self,key,source,error):self.add(key,None,None,source,status='ERROR',reason=str(error)[:350])
 def safe(self,key,fn):
  try:fn()
  except Exception as e:self.fail(key,'see source_probes',e)
 def cih_esf(self):
  try:
   response=self.get('cih_esf_100',CIH_URL)
   block=parse_cih_esf_html(response.content.decode('utf-8-sig'))
   if block['period']>self.cutmonth:raise ValueError('中指当期比指定观察月更新')
   print('[CIH] '+json.dumps({'period':block['period'],'national_months':len(block['national']),
     'cities':len(block['cities']),'source':CIH_URL},ensure_ascii=False),flush=True)
  except (requests.RequestException, ValueError, KeyError, TypeError) as error:
   block={'status':'NEED_WEB','source':CIH_URL,'reason':str(error)[:350]}
   print('[CIH] '+block['reason'],flush=True)
  self.series['cih_esf_100']=block
  return block

 def macro(self):
  specifications=[('money','RPT_ECONOMY_CURRENCY_SUPPLY'),('gdp','RPT_ECONOMY_GDP'),('cpi','RPT_ECONOMY_CPI'),('ppi','RPT_ECONOMY_PPI'),('confidence','RPT_ECONOMY_FAITH_INDEX'),('lpr','RPTA_WEB_RATE'),]
  sorters={'lpr':'TRADE_DATE','bond':'SOLAR_DATE','margin':'DIM_DATE'}
  def job(spec):
   key,report=spec
   try:
    latest_only=self.incremental and key in ['margin','lpr']
    rows=self.em(key,report,sorters.get(key,'REPORT_DATE'),size=1 if latest_only else 2000,all_pages=not latest_only);self.internal[key]=rows;self.series[key]=rows
    row=rows[0];period=str(row.get(sorters.get(key,'REPORT_DATE')))[:10];src=EM+'?reportName='+report
    fields={'money':[('m2_yoy','BASIC_CURRENCY_SAME','%'),('m1_yoy','CURRENCY_SAME','%')],'cpi':[('cpi_yoy','NATIONAL_SAME','%')],'ppi':[('ppi_yoy','BASE_SAME','%')],'confidence':[('consumer_confidence','CONSUMERS_FAITH_INDEX','index')],'lpr':[('lpr_5y','LPR5Y','%')],'margin':[('financing_buy_amount','RZMRE','CNY yuan')],'gdp':[('gdp_real_yoy_ytd','SUM_SAME','%')],'bond':[]}
    for id_,field,unit in fields[key]:self.add(id_,number(row.get(field)),period,src,unit,reason='Vendor republishes official data; field='+field)
    if key=='money':
     m1=number(row.get('CURRENCY_SAME'));m2=number(row.get('BASIC_CURRENCY_SAME'))
     self.add('m1_m2_spread',m1-m2 if m1 is not None and m2 is not None else None,period,src,'percentage points',reason='M1 scope revised from 2025; do not compare raw pre/post scope levels indiscriminately.')
   except Exception as e:self.fail(key,EM+'?reportName='+report,e)
  with cf.ThreadPoolExecutor(max_workers=5) as ex:list(ex.map(job,[spec for spec in specifications if not (self.incremental and spec[0]=='bond')]))
  # Official curve is preferred to opaque vendor column codes.
  try:
   u='https://yield.chinabond.com.cn/cbweb-cbrc-web/cbrc/showCbrc';r=self.get('chinabond_official',u)
   for table in html_tables(r.content):
    headers=next((x for x in table if any(re.fullmatch(r'10\s*年',c) for c in x)),None)
    if not headers:continue
    col=next(i for i,c in enumerate(headers) if re.fullmatch(r'10\s*年',c))
    row=next((x for x in table if x and x[0]=='ChinaBond Government Bond Yield Curve'),None)
    date=re.search(r'\d{4}-\d{2}-\d{2}',' '.join(headers))
    if row and date and date.group()<=self.asof:
     self.add('cgb_10y_yield',number(row[col]),date.group(),u,'%',method='auto_official_html',reason='ChinaBond Government Bond Yield Curve / 10Y');break
   else:raise ValueError('10Y official curve row not mapped')
  except Exception as e:self.fail('cgb_10y_yield','ChinaBond',e)
 def pbc_year(self,year,yearurl):
  page=self.get('pbc_year_'+str(year),yearurl);soup=BeautifulSoup(page.content,'html.parser')
  link=next((a for a in soup.find_all('a',href=True) if '金融机构信贷收支统计' in a.get_text()),None)
  if link:
   url=urljoin(PBC,link['href']);soup=BeautifulSoup(self.get('pbc_credit_index_'+str(year),url).content,'html.parser')
  target=None
  for td in soup.find_all(['td','p']):
   text=compact(td.get_text(' ',strip=True))
   if text.startswith('金融机构人民币信贷收支表') and '存款类金融机构人民币' not in text:
    parent=td.find_parent('tr') or td.parent
    a=next((a for a in parent.find_all('a',href=True) if a.get_text(strip=True).lower() in ['htm','html']),None)
    if a:target=urljoin(PBC,a['href']);break
  if not target:raise ValueError('No matching financial-institutions RMB HTML table; no depositor-subset substitution')
  content=self.get('pbc_credit_'+str(year),target).content
  tables=html_tables(content)
  for rows in tables:
   try:
    parsed=parse_credit_table(rows)
    if parsed:
     if not all(k.startswith(str(year)+'-') for k in parsed):raise ValueError('Archive year does not match table year')
     for v in parsed.values():
      if all(v.get(k) is not None for k in ['demand','term','deposit']) and abs(v['demand']+v['term']-v['deposit'])>.1:raise ValueError('Household deposit components do not reconcile')
     if '亿元' not in compact(BeautifulSoup(content,'html.parser').get_text()):raise ValueError('RMB 100-million unit missing')
     return {k:{**v,'source':target} for k,v in parsed.items() if k<=self.cutmonth}
   except (StopIteration,ValueError):continue
  raise ValueError('Household columns not mapped')
 def households(self):
  url=PBC+'/diaochatongjisi/116219/116319/index.html';page=self.get('pbc_year_directory',url);s=BeautifulSoup(page.content,'html.parser')
  years={int(m.group(1)):urljoin(PBC,a['href']) for a in s.find_all('a',href=True) for m in [re.search(r'(\d{4})年统计数据',a.get_text())] if m}
  self.internal['pbc_year_urls']=years
  balances={};failures={}
  def fetch(year):
   if self.incremental and is_sealed_year(self.history,year,int(self.asof[:4])):
    self.reused_years.append(year);return year,restore_households(self.history,year),None
   self.fetched_years.append(year)
   try:return year,self.pbc_year(year,years[year]),None
   except Exception as e:return year,{},str(e)
  chosen=range(2015,int(self.asof[:4])+1)
  with cf.ThreadPoolExecutor(max_workers=5) as ex:
   for year,values,error in ex.map(fetch,[y for y in chosen if y in years]):
    balances.update(values)
    if error:failures[str(year)]=error
  self.series['household_balances']=balances;self.internal['households']=balances;self.internal['household_archive_failures']=failures
  if not balances:raise ValueError('All household archive probes failed: '+str(failures))
  latest=max(balances);b=balances[latest];source=b['source']
  for id_,field in [('household_deposits','deposit'),('household_loans','loans'),('household_demand_deposits','demand'),('household_term_and_other_deposits','term')]:self.add(id_,b.get(field)/10000 if b.get(field) is not None else None,latest,source,'CNY trillion',method='auto_official_html')
  self.add('household_net_deposits',(b['deposit']-b['loans'])/10000,latest,source,'CNY trillion',method='derived',formula='household deposits minus household loans; not total household net worth')
  self.add('household_term_share',b['term']/b['deposit']*100 if b.get('term') is not None else None,latest,source,'%',method='derived',reason='Includes term AND other deposits; not pure fixed-term deposits.')
  prev=balances.get(month_shift(latest,-12),{});demand=b.get('demand');prior=prev.get('demand')
  self.add('household_demand_yoy',(demand/prior-1)*100 if demand is not None and prior else None,latest,[source,prev.get('source')],'%',method='derived',reason='' if prior else 'Same-month prior-year balance unavailable')
  changes=[]
  for period in sorted(balances):
   b=balances[period];prev=balances.get(month_shift(period,-1),{})
   if b.get('mlt') is not None and prev.get('mlt') is not None:changes.append({'period':period,'value':b['mlt']-prev['mlt'],'unit':'CNY 100 million','source':b['source'],'status':'OK'})
  self.series['household_mlt_balance_changes']=changes
  recent=changes[-12:]
  self.add('household_mlt_balance_change',recent[-1]['value'] if recent else None,recent[-1]['period'] if recent else None,source,'CNY 100 million',method='derived',reason='Month-end STOCK difference, NOT official net new lending; may contain write-offs/reclassifications.',last_12_months=recent)
  self.add('household_mlt_new_loans',None,latest,PBC+'/diaochatongjisi/','CNY 100 million',reason='NEED_WEB: official monthly new-loan flow not inferred from balance differences. Obtain original monthly Financial Statistics release; parse YTD changes carefully.',method='web_or_manual_supplement',last_12_months=[{'value':None,'period':month_shift(latest,-i),'source':PBC,'status':'NEED_WEB','reason':'Official monthly flow not retrieved; balance change available separately'} for i in range(11,-1,-1)])
 def gdp_and_ratios(self):
  rows=self.internal.get('gdp',[]);balances=self.internal.get('households',{})
  if not rows:raise ValueError('GDP source unavailable')
  cumulative={}
  for row in rows:
   date=str(row['REPORT_DATE'])[:10];year=int(date[:4]);q=(int(date[5:7])+2)//3
   value=number(row.get('DOMESTICL_PRODUCT_BASE'))
   if value is not None:cumulative[(year,q)]=value
  last=rows[0];date=str(last['REPORT_DATE'])[:10];year=int(date[:4]);q=(int(date[5:7])+2)//3;period='%04d-%02d'%(year,q*3)
  src=EM+'?reportName=RPT_ECONOMY_GDP'
  annual=[(y,v) for (y,k),v in cumulative.items() if k==4]
  annual.sort();ay,av=annual[-1]
  self.add('nominal_gdp_latest_annual',av/10000,str(ay),src,'CNY trillion',reason='Current-price annual GDP; vendor historical revisions may differ from original release.')
  ttm=cumulative.get((year,q)) if q==4 else None
  if q<4 and all(k in cumulative for k in [(year,q),(year-1,4),(year-1,q)]):ttm=cumulative[(year,q)]+cumulative[(year-1,4)]-cumulative[(year-1,q)]
  self.add('nominal_gdp_ttm',ttm/10000 if ttm else None,period,src,'CNY trillion',method='derived',formula='current-year cumulative GDP + prior full-year GDP - prior same-quarter cumulative GDP')
  prev=cumulative.get((year-1,q));current=cumulative[(year,q)]
  self.add('gdp_nominal_yoy_ytd',(current/prev-1)*100 if prev else None,period,src,'%',method='derived',reason='Ratio of vendor current-price YTD levels, NOT official comparable-price real GDP growth. Revision-base caveat.')
  history=[]
  for y in range(2015,year+1):
   bp='%04d-12'%y;den=cumulative.get((y,4));kind='year-end net deposits / full-year GDP'
   if y==year:bp=period;den=ttm;kind='quarter-end net deposits / trailing-four-quarter GDP'
   if self.incremental and is_sealed_year(self.history,y,year):
    cached=self.history.get('resident_pessimism_ratio',{}).get(bp,{});cached_gdp=self.history.get('resident_ratio_nominal_gdp',{}).get(bp,{})
    if cached.get('status')=='OK' and cached_gdp.get('status')=='OK':den=cached_gdp['value']*10000
   ratio=household_ratio(balances.get(bp,{}),den,bp,bp)
   history.append({'year':y,'value':ratio['ratio'] if ratio else None,'period':bp,'source':[balances.get(bp,{}).get('source'),src],'status':'OK' if ratio else 'NEED_WEB','reason':'' if ratio else 'Missing aligned household balances or GDP','denominator_method':kind,**(ratio or {})})
  self.series['resident_pessimism_history']=history
  valid=[r for r in history if r['value'] is not None]
  if valid:
   latest=valid[-1];self.add('resident_pessimism_ratio',latest['value'],latest['period'],latest['source'],'ratio',method='derived',formula='RMB household net deposits / current-price GDP (TTM for latest quarter)',components={k:latest[k] for k in ['net_deposits_trillion','nominal_gdp_trillion','balance_period','gdp_period']},reason='Custom research proxy requested by user; not an official PBOC/NBS index or direct measurement of sentiment.')
  else:self.add('resident_pessimism_ratio',None,None,src,'ratio',reason='No aligned numerator/denominator')
 def tsf(self):
  yearurl=self.internal.get('pbc_year_urls',{}).get(int(self.asof[:4]))
  if not yearurl:raise ValueError('Current-year PBOC archive URL unavailable')
  yearpage=BeautifulSoup(self.get('tsf_year_index',yearurl).content,'html.parser')
  anchor=next((a for a in yearpage.find_all('a',href=True) if '社会融资规模' in a.get_text()),None)
  if not anchor:raise ValueError('Current-year AFRE directory not found')
  u=urljoin(PBC,anchor['href'])
  soup=BeautifulSoup(self.get('tsf_index',u).content,'html.parser')
  mapped={}
  for kind,title in [('stock','社会融资规模存量统计表'),('flow','社会融资规模增量统计表')]:
   try:
    target=None
    for td in soup.find_all(['td','p']):
     if compact(td.get_text()).startswith(title):
      parent=td.find_parent('tr') or td.parent
      a=next((a for a in parent.find_all('a',href=True) if a.get_text(strip=True).lower()=='htm'),None)
      if a:target=urljoin(PBC,a['href']);break
    if not target:raise ValueError('TSF table link unavailable: '+kind)
    content=self.get('tsf_'+kind,target).content
    unit_text=compact(BeautifulSoup(content,'html.parser').get_text())
    expected_unit='万亿元' if kind=='stock' else '亿元'
    if expected_unit not in unit_text:raise ValueError('AFRE table currency unit not verified')
    tables=html_tables(content)
    for table in tables:
     months=parse_tsf_table(table,kind,self.cutmonth)
     if months:
      period=max(months);data=months[period]
      if kind=='stock':self.add('tsf_stock_yoy',data['growth'],period,target,'%',method='auto_official_html')
      else:self.add('tsf_new',data['value'],period,target,'CNY 100 million',method='auto_official_html',reason='Published monthly AFRE increase; table unit verified as 100 million yuan.')
      mapped[kind]=months;break
    if kind not in mapped:raise ValueError('TSF cells not mapped: '+kind)
   except Exception as e:self.fail('tsf_stock_yoy' if kind=='stock' else 'tsf_new',u,e)
  self.series['tsf']=mapped
 def prices(self):
  node=shutil.which('node')
  def job(symbol):
   source='https://finance.sina.com.cn/realstock/company/'+symbol+'/hisdata/klc_kl.js' if symbol!='.NDX' else 'https://finance.sina.com.cn/staticdata/us/.NDX'
   rows=None;errors=[]
   try:
    if not node:raise ValueError('Node unavailable for compressed Sina public response')
    r=self.get('prices_'+symbol,source);encoded=r.text.split('=',1)[1].split(';',1)[0].strip().strip('"')
    js=DECODER+'\nprocess.stdout.write(JSON.stringify(d('+json.dumps(encoded)+')));'
    proc=subprocess.run([node],input=js,text=True,capture_output=True,timeout=20,check=True)
    rows=json.loads(proc.stdout)
    for row in rows:row['date']=str(row['date'])[:10]
   except Exception as e:errors.append(str(e))
   if rows is None and symbol!='.NDX':
    try:
     source='https://web.ifzq.gtimg.cn/appstock/app/fqkline/get'
     j=self.get('tencent_'+symbol,source,{'param':symbol+',day,,,640,qfq'}).json();part=j['data'][symbol];values=part.get('day') or part.get('qfqday')
     rows=[{'date':v[0],'close':float(v[2])} for v in values]
    except Exception as e:errors.append(str(e))
   if rows is None:self.fail('index_'+symbol,source,'; '.join(errors));return
   try:
    v=market_snapshot(rows,self.asof)
    self.internal[symbol]=sorted([r for r in rows if r['date']<=self.asof],key=lambda r:r['date'])
    self.series['prices_'+symbol]=self.internal[symbol][-320:]
    self.add('index_'+symbol,v,v['date'],source,'price-index points',reason='No live/intraday quote mixed into completed daily bars.',fallback_errors=errors)
   except Exception as e:self.fail('index_'+symbol,source,e)
  with cf.ThreadPoolExecutor(max_workers=4) as ex:list(ex.map(job,['sh000001','sh000300','sz399006','sh000688','sh000015','.NDX']))
 def housing(self):
  cities=['上海','北京','深圳','杭州','成都']
  for city in cities:
   try:
    rows=self.em('housing_'+city,'RPT_ECONOMY_HOUSE_PRICE',filter_='(CITY="'+city+'")')
    rows=[r for r in rows if str(r['REPORT_DATE'])[:7]<=self.cutmonth]
    if not rows:raise ValueError('No city housing rows')
    last=rows[0];period=str(last['REPORT_DATE'])[:7];source=EM+'?reportName=RPT_ECONOMY_HOUSE_PRICE&CITY='+city
    for name,field in [('mom','SECOND_HOUSE_SEQUENTIAL'),('yoy','SECOND_HOUSE_SAME'),('base_index','SECOND_HOUSE_BASE')]:
     v=number(last.get(field));value=v-100 if v is not None and name!='base_index' else v
     self.add('housing_'+city+'_'+name,value,period,source,'%' if name!='base_index' else 'published base index',reason='Index minus100 for percentage change.' if name!='base_index' else 'Vendor base field may be null; no fabricated fixed-base index. Base year must accompany any manual supplement.')
    series=[{'period':str(r['REPORT_DATE'])[:7],'mom_index':r.get('SECOND_HOUSE_SEQUENTIAL')} for r in rows]
    self.series['housing_'+city]=series
    dd=chained_drawdown(series)
    self.add('housing_'+city+'_drawdown_2021',dd['drawdown_pct'] if dd else None,period,source,'%',method='derived',reason='' if dd else 'Incomplete monthly chain from 2021; no patching/interpolation.',calculation=dd)
   except Exception as e:self.fail('housing_'+city,EM,e)
 def official_web(self):
  # Bounded official-page discovery; seed URLs provide last known official releases,
  # never hardcoded numeric observations. Freshness remains explicit in period.
  indexes={}
  for category in ['zxfb','sjjd']:
   u=NBS+'/sj/'+category+'/index.html'
   try:indexes[category]=BeautifulSoup(self.get('nbs_index_'+category,u).content,'html.parser')
   except Exception:indexes[category]=BeautifulSoup('','html.parser')
  def choose(category,contains,seed):
   soup=indexes[category]
   a=next((a for a in soup.find_all('a',href=True) if contains in a.get_text()),None)
   return urljoin(NBS+'/sj/'+category+'/index.html',a['href']) if a else seed
  tasks=[('core_cpi',choose('sjjd','CPI和PPI','https://www.stats.gov.cn/sj/sjjd/202612/t20261209_1966047.html')),
         ('resident_income',choose('zxfb','居民收入和消费支出','https://www.stats.gov.cn/sj/zxfb/202610/t20261019_1965612.html')),
         ('property',choose('zxfb','全国房地产市场基本情况','https://www.stats.gov.cn/sj/zxfb/202611/t20261116_1965840.html'))]
  for key,url in tasks:
   try:
    r=self.get('nbs_'+key,url);soup=BeautifulSoup(r.content,'html.parser');body=soup.select_one('.TRS_Editor') or soup.select_one('.content') or soup;text=compact(body.get_text(' ',strip=True))
    title=soup.title.get_text() if soup.title else ''
    if key=='core_cpi':
     m=re.search(r'(\d{4})年(\d{1,2})月份',title);period='%s-%02d'%(m.group(1),int(m.group(2))) if m else None
     match=re.search(r'核心CPI(?:同比)?(上涨|下降)([\d.]+)%',text)
     value=float(match.group(2))*(-1 if match.group(1)=='下降' else 1) if match else None
     self.add('core_cpi_yoy',value,period,url,'%',method='auto_official_web',reason='Official interpretation text; schema/phrasing changes require manual repair.')
    elif key=='resident_income':
     yr=re.search(r'(\d{4})年',title);q='09' if '前三季度' in title else '06' if '上半年' in title else '03' if '一季度' in title else '12';period=yr.group(1)+'-'+q if yr else None
     m=re.search(r'全国居民人均可支配收入([\d,]+)元.*?名义增长([\d.]+)%.*?实际增长([\d.]+)%',text)
     self.add('disposable_income_nominal_yoy',float(m.group(2)) if m else None,period,url,'%',method='auto_official_web',reason='National mean per capita disposable income, YTD nominal; not median, fiscal income or urban-only.',level_yuan=float(m.group(1).replace(',','')) if m else None,real_yoy_pct=float(m.group(3)) if m else None)
    else:
     m=re.search(r'(\d{4})年1[—\-－至](\d{1,2})月份',title);period='%s-%02d'%(m.group(1),int(m.group(2))) if m else None
     tables=html_tables(r.content)
     for id_,label in [('property_investment_yoy','房地产开发投资'),('housing_starts_yoy','房屋新开工面积'),('property_sales_area_yoy','新建商品房销售面积'),('property_sales_value_yoy','新建商品房销售额')]:
      row=next((row for table in tables for row in table if row and compact(row[0]).startswith(label)),None)
      value=number(row[2]) if row and len(row)>2 else None
      self.add(id_,value,period,url,'%',method='auto_official_web',reason='Year-to-date official comparable growth, not monthly growth.',level=number(row[1]) if row and len(row)>1 else None)
   except Exception as e:self.fail(key,url,e)
 def derivatives(self):
  sh=self.indicators.get('index_sh000001',{});cy=self.indicators.get('index_sz399006',{})
  original_cy=cy
  if sh.get('status')=='OK' and cy.get('status')=='OK' and sh['period']!=cy['period']:
   sh_bars=self.internal.get('sh000001',[]);cy_bars=self.internal.get('sz399006',[])
   common=sorted({r['date'] for r in sh_bars}&{r['date'] for r in cy_bars})
   if common:
    day=common[-1]
    sh={**sh,'period':day,'value':market_snapshot(sh_bars,day)}
    cy={**cy,'period':day,'value':market_snapshot(cy_bars,day)}
  if sh.get('status')=='OK' and cy.get('status')=='OK' and sh['period']==cy['period']:
   a=sh['value'];b=cy['value']
   self.add('sh_cyb_bias60_spread',a['bias60_pct']-b['bias60_pct'],sh['period'],[sh['source'],cy['source']],'percentage points',method='derived',formula='SH Bias60 minus CYB Bias60, not raw index-point difference',reason='Computed at latest common completed bar date; individual index snapshots may have newer dates.')
   self.add('sh_minus_cyb_points',a['close']-b['close'],sh['period'],[sh['source'],cy['source']],'index points',method='derived')
  else:
   for key in ['sh_cyb_bias60_spread','sh_minus_cyb_points']:self.add(key,None,None,'Sina/Tencent',reason='Need at least60 observations through a shared completed bar date')
  cy=original_cy
  m2=self.indicators.get('m2_yoy',{});latest=cy.get('value') if cy.get('status')=='OK' else None
  if latest and m2.get('status')=='OK':
   state=None;last_event=None;prices=self.internal.get('sz399006',[]);money=self.internal.get('money',[]);releases=[]
   for r in money:
    period=str(r['REPORT_DATE'])[:7];release=month_shift(period,1)+'-15';val=number(r.get('BASIC_CURRENCY_SAME'))
    if val is not None:releases.append((release,val))
   releases.sort();ri=-1
   for i,row in enumerate(prices):
    if i<59:continue
    while ri+1<len(releases) and releases[ri+1][0]<=row['date']:ri+=1
    if ri<0:continue
    ma=sum(float(x['close']) for x in prices[i-59:i+1])/60;bias=(float(row['close'])/ma-1)*100
    result=switch_action(bias,releases[ri][1],state)
    if result['state']!='UNKNOWN' and result['state']!=state:last_event={'date':row['date'],'state':result['state'],'m2_used':releases[ri][1],'release_date_assumption':'next-month 15th; conservative proxy, not historical verified publication dates'}
    state=result['state'] if result['state']!='UNKNOWN' else None
   result=switch_action(latest['bias60_pct'],m2['value'],state)
   self.add('mvp_2a_cyb_switch',result['value'],latest['date'],[cy['source'],m2['source']],'state',method='derived',details=result,last_reconstructed_transition=last_event,reason='Only CYB tactical sleeve. Other sleeves unaffected. Snapshot signal applies next session; band holds prior state. Historical reconstruction uses conservative next-month-15th M2 availability proxy and is not a PIT backtest. Missing state in band remains UNKNOWN.')
  else:self.add('mvp_2a_cyb_switch',None,cy.get('period'),['CYB price','M2'],reason='Need valid CYB and M2; no guessed threshold/state.')
 def supplements(self):
  specs=[('survey_house_price_up','NEED_WEB_QUARTERLY: PBOC Urban Depositor Survey, future house-price rise share'),('survey_house_price_down','NEED_WEB_QUARTERLY: PBOC future house-price fall share'),('survey_home_purchase_intent','NEED_WEB_QUARTERLY: PBOC home purchase intention share'),('turnover_sh_sz','Need official same-day SH+SZ stock turnover, validated scope/unit; no sum of Shenzhen component-index constituent turnover'),('financing_buy_turnover_ratio','Need same-date, same-universe financing-buy amount and stock turnover denominator; do not mix total margin balance with purchases')]
  for key,reason in specs:self.add(key,None,None,PBC if key.startswith('survey') else 'SSE/SZSE official statistics',reason=reason,method='web_or_manual_supplement')
  for city in ['上海','北京','深圳','杭州','成都']:
   for metric in ['secondhand_monthly_contracts','listing_inventory','household_debt_growth']:
    self.add('manual_'+city+'_'+metric,None,None,'Local housing authority/PBOC branch release',reason='No stable, verified public JSON adapter installed. Use dated official release with city, unit and coverage; listing platforms need authorization and coverage checks.',method='web_or_manual_supplement')
  self.add('manual_上海_rental_yield',None,None,'Official or licensed housing sample',reason='Requires matched sale-price/rent sample, vacancy/fees definition and date; do not infer city yield from unpaired averages.',method='web_or_manual_supplement')
  self.internal['supplement_surface_probes']={}
  # No landing-page probes: availability does not establish a usable monthly API.
 def regional_catalog(self,key,url,pattern,quarterly=False,max_pages=4,prior_needed=True):
  found={};seen=set();page=url
  for n in range(max_pages):
   if not page or page in seen:break
   seen.add(page);r=self.get(key+'_directory_'+str(n+1),page);soup=BeautifulSoup(r.content,'html.parser')
   for a in soup.find_all('a',href=True):
    title=compact(a.get_text(' ',strip=True));match=re.search(pattern,title)
    if not match:continue
    year=int(match.group(1));month=match.group(2)
    period='%d-Q%d'%(year,{'一':1,'二':2,'三':3,'四':4}.get(month,int(month) if month.isdigit() else 0)) if quarterly else '%04d-%02d'%(year,int(month))
    if period[:4]>self.asof[:4] or (not quarterly and period>self.cutmonth):continue
    if quarterly and '%s-%02d'%(year,int(period[-1])*3)>self.cutmonth:continue
    found.setdefault(period,{'period':period,'title':title,'url':urljoin(page,a['href'])})
   if found:
    latest=max(found);target='%04d-%s'%(int(latest[:4])-1,latest[5:])
    if not prior_needed or target in found:break
   next_link=next((a for a in soup.find_all('a') if compact(a.get_text())=='下一页'),None)
   target=next_link.get('href') or next_link.get('tagname') if next_link else None
   if not target or not target.startswith(('/','http')):break
   page=urljoin(page,target)
  if not found:raise ValueError('No dated official report in validated directory')
  return found
 def city_attachment(self,key,entry):
  response=self.get(key+'_detail',entry['url']);soup=BeautifulSoup(response.content,'html.parser')
  a=next((a for a in soup.find_all('a',href=True) if re.search(r'\.xlsx?(?:[?#]|$)',a['href'],re.I)),None)
  if a is None:raise ValueError('No XLS/XLSX attachment in official detail')
  url=urljoin(entry['url'],a['href']);response=self.get(key+'_workbook',url)
  return read_city_workbook(response.content,key.split('_')[0],entry['period']),url
 def regional_city(self,city):
  directory={'sh':'https://shanghai.pbc.gov.cn/fzhshanghai/113592/index.html','bj':'https://beijing.pbc.gov.cn/beijing/132014/index.html'}[city]
  catalog=self.regional_catalog(city,directory,r'(\d{4})年(\d{1,2})月.*金融统计数据')
  period=max(catalog);prior_period='%04d-%s'%(int(period[:4])-1,period[5:]);current,url=self.city_attachment(city+'_latest',catalog[period]);prior={};prior_url=None;prior_reason=''
  try:
   if prior_period not in catalog:raise ValueError('Same month last year not found in bounded catalog scan')
   if self.incremental and all(self.history.get(city+'_household_'+key,{}).get(prior_period,{}).get('value') is not None for key in ['deposits','demand_deposits','term_deposits','loans','mlt_loans']):
    prior={field:self.history[city+'_household_'+key][prior_period]['value'] for field,key in [('deposit','deposits'),('demand','demand_deposits'),('term','term_deposits'),('loans','loans'),('mlt','mlt_loans')]};prior_url=self.history[city+'_household_loans'][prior_period]['source']
   else:prior,prior_url=self.city_attachment(city+'_prior',catalog[prior_period])
  except Exception as e:prior_reason=str(e)
  self.series[city+'_household_official']={'period':period,'prior_period':prior_period,'scope':'本外币，亿元人民币；同一口径跨年比较，外币折算汇率变化可能影响同比','current':current,'prior':prior,'source':url,'prior_source':prior_url,'report_url':catalog[period]['url'],'prior_error':prior_reason}
  def field(k):return current.get(k)
  def yoy(k):return aligned_city_yoy(field(k),prior.get(k),period,prior_period) if prior else None
  definitions=[('household_loans',lambda:field('loans'),'亿元人民币','auto_official_xlsx'),('household_loans_yoy',lambda:yoy('loans'),'%','derived'),('household_mlt_loans',lambda:field('mlt'),'亿元人民币','auto_official_xlsx'),('household_mlt_loans_yoy',lambda:yoy('mlt'),'%','derived'),('household_deposits',lambda:field('deposit'),'亿元人民币','auto_official_xlsx'),('household_demand_deposits',lambda:field('demand'),'亿元人民币','auto_official_xlsx'),('household_demand_yoy',lambda:yoy('demand'),'%','derived'),('household_term_share',lambda:field('term')/field('deposit')*100 if field('term') is not None and field('deposit') else None,'%','derived'),('household_net_deposits',lambda:field('deposit')-field('loans') if field('deposit') is not None and field('loans') is not None else None,'亿元人民币','derived')]
  if city=='sh':definitions += [('household_loans_ytd_change',lambda:field('loans_ytd'),'亿元人民币','auto_official_xlsx'),('household_mlt_loans_ytd_change',lambda:field('mlt_ytd'),'亿元人民币','auto_official_xlsx'),('household_net_deposits_yoy',lambda:aligned_city_yoy(field('deposit')-field('loans'),prior.get('deposit')-prior.get('loans'),period,prior_period) if all(x is not None for x in [field('deposit'),field('loans'),prior.get('deposit'),prior.get('loans')]) else None,'%','derived')]
  for suffix,fn,unit,method in definitions:
   key=city+'_'+suffix
   try:
    val=fn();reason='本外币，折合亿元人民币；定期占比包含其他存款。比年初增减为YTD存量变化，非当月新增。'
    if 'yoy' in suffix:reason+=' 同比仅比较去年同月本外币表；'+prior_reason
    self.add(key,val,period,[url,prior_url] if 'yoy' in suffix else url,unit,method=method,reason=reason,scope='households_RMB_and_FX',comparison_period=prior_period if 'yoy' in suffix else None)
   except Exception as e:self.fail(key,url,e)
  name={'sh':'上海','bj':'北京'}[city];target=city+'_household_loans_yoy';record=self.indicators[target].copy();record['alias_for']=target;record['reason']='Alias: '+target+'；居民本外币住户贷款余额同比，非债务/GDP杠杆率。';record['collection_method']='derived'
  self.indicators['manual_'+name+'_household_debt_growth']=record
 def shenzhen_official(self):
  directory='https://shenzhen.pbc.gov.cn/shenzhen/122786/index.html';catalog=self.regional_catalog('sz',directory,r'(\d{4})年(\d{1,2})月深圳市金融统计数据报告',prior_needed=False)
  period=max(catalog);url=catalog[period]['url'];r=self.get('sz_latest_detail',url);text=BeautifulSoup(r.content,'html.parser').get_text(' ',strip=True);values=parse_shenzhen_report(text,period)
  for suffix,value in values.items():
   self.add('sz_household_'+suffix,value,period,url,'亿元人民币',method='auto_official_web',reason='正文人民币住户前N个月累计增减，非本外币余额、非当月增减、非贷款余额同比；不以企业中长期贷款冒充住户。',scope='households_RMB',measurement='YTD increase/decrease')
  record=self.indicators['manual_深圳_household_debt_growth'];record.update(period=period,source=url,reason='Official HTML supplies YTD household loan changes only. Balance/year-ago denominator not obtained; no growth rate inferred from change alone.',related_indicator='sz_household_loans_ytd_change')
 def depositor_survey_official(self):
  directory=PBC+'/diaochatongjisi/116219/116227/index.html';catalog=self.regional_catalog('depositor_survey',directory,r'(\d{4})年第([一二三四1-4])季度城镇储户问卷调查报告',quarterly=True,prior_needed=False)
  period=max(catalog);url=catalog[period]['url'];r=self.get('depositor_survey_detail',url);soup=BeautifulSoup(r.content,'html.parser');text=soup.get_text(' ',strip=True);method='auto_official_html';source=url
  # The latest official static HTML is a PDF landing page, not report body.
  if '对下季房价' not in compact(text) and '更多储蓄' not in text:
   a=next((a for a in soup.find_all('a',href=True) if re.search(r'\.pdf(?:[?#]|$)',a['href'],re.I)),None)
   if a is None:raise ValueError('No survey HTML body or official PDF')
   source=urljoin(url,a['href']);r=self.get('depositor_survey_pdf',source)
   import fitz
   doc=fitz.open(stream=r.content,filetype='pdf')
   try:text='\n'.join(p.get_text() for p in doc)
   finally:doc.close()
   method='auto_official_pdf'
  self.series['depositor_survey_official_text']={'period':period,'source':source,'landing_url':url,'text':text}
  values=parse_depositor_survey(text)
  normalized=compact(text);house=normalized[normalized.find('对下季房价'):]
  for key,label in [('survey_house_price_flat','基本不变'),('survey_house_price_uncertain','看不准')]:
   m=re.search(r'([\d.]+)%的居民(?:预期)?[“\"]'+label,house[:450]);values[key]=float(m.group(1)) if m else None
  for key,value in values.items():
   try:
    reason='城镇储户样本占比，非全国人口占比；按报告所属季度记录，不将抓取日期当调查季度。'
    if value is None:reason+=' 最新报告未明确披露该项精确占比（购房未列入支出前五项），不能填零、由排名推算或混入旧季度。需官方原始明细或人工补充。'
    self.add(key,value,period,source,'%',method=method if value is not None else 'web_or_manual_supplement',reason=reason,landing_url=url)
   except Exception as e:self.fail(key,source,e)
 def official_v2(self):
  # Placeholders are installed first; successful official adapters replace them.
  for key,fn in [('sh_official',lambda:self.regional_city('sh')),('bj_official',lambda:self.regional_city('bj')),('sz_official',self.shenzhen_official),('survey_official',self.depositor_survey_official)]:self.safe(key,fn)
  # Complete V2 registry even when an adapter fails before parsing individual fields.
  groups={'sh':['household_loans','household_loans_yoy','household_loans_ytd_change','household_mlt_loans','household_mlt_loans_yoy','household_mlt_loans_ytd_change','household_deposits','household_demand_deposits','household_demand_yoy','household_term_share','household_net_deposits','household_net_deposits_yoy'],'bj':['household_loans','household_loans_yoy','household_mlt_loans','household_mlt_loans_yoy','household_deposits','household_demand_deposits','household_demand_yoy','household_term_share','household_net_deposits'],'sz':['household_deposits_ytd_change','household_loans_ytd_change','household_mlt_loans_ytd_change']}
  for city,fields in groups.items():
   for suffix in fields:
    key=city+'_'+suffix
    if key not in self.indicators:self.add(key,None,None,'PBOC regional official directory',status='ERROR',reason='Official adapter failed; see module/source_probes',method='auto_official_xlsx' if city!='sz' else 'auto_official_web')
  if 'survey_more_saving_intent' not in self.indicators:self.add('survey_more_saving_intent',None,None,PBC,status='ERROR',reason='Survey adapter failed; see source_probes')

 def finish(self):
  # Ensure complete registry even when an entire adapter failed.
  required=['m2_yoy','m1_yoy','m1_m2_spread','tsf_stock_yoy','tsf_new','household_deposits','household_demand_deposits','household_term_and_other_deposits','household_term_share','household_demand_yoy','household_loans','household_net_deposits','household_mlt_new_loans','household_mlt_balance_change','nominal_gdp_latest_annual','nominal_gdp_ttm','gdp_nominal_yoy_ytd','gdp_real_yoy_ytd','resident_pessimism_ratio','cpi_yoy','core_cpi_yoy','ppi_yoy','consumer_confidence','disposable_income_nominal_yoy','lpr_5y','cgb_10y_yield']
  
  required+=['housing_'+city+'_'+field for city in ['上海','北京','深圳','广州','杭州','成都'] for field in ['mom','yoy','drawdown_2021']]
  for key in required:
   if key not in self.indicators:self.add(key,None,None,'see source_probes',status='ERROR',reason='Upstream adapter failed; see module error record.')
  counts={s:sum(r['status']==s for r in self.indicators.values()) for s in ['OK','NEED_WEB','ERROR']}
  summary={'counts':counts,'baseline_v1_counts':{'OK':54,'NEED_WEB':27,'ERROR':0},'baseline_v1_indicator_records':81,'new_indicator_records_vs_v1':len(self.indicators)-81,'total_indicator_records':len(self.indicators),'ok_methods':{m:sum(r['status']=='OK' and r['collection_method']==m for r in self.indicators.values()) for m in ['auto_api','auto_official_html','auto_official_web','auto_official_xlsx','auto_official_pdf','derived']},'reliability':'One successful live run does not prove 100% long-term stability. Raw retrieval successes and parsed field successes are counted separately.'}
  out={'as_of':self.asof,'version':'3.0','task_id':os.environ.get('CURRENT_TASK_ID'),'generated_at':self.today,'summary':summary,'auto_api':{k:v for k,v in self.indicators.items() if v['collection_method']=='auto_api'},'auto_official_web_and_derived':{k:v for k,v in self.indicators.items() if v['collection_method'] not in ['auto_api','web_or_manual_supplement']},'web_or_manual_supplement':{k:v for k,v in self.indicators.items() if v['collection_method']=='web_or_manual_supplement'},'indicators':self.indicators,'series':self.series,'source_probes':self.probes,'household_archive_failures':self.internal.get('household_archive_failures',{}),'supplement_surface_probes':self.internal.get('supplement_surface_probes',{}),'methodology':['Balances are end-of-period RMB financial-institutions household amounts, converted from 100 million to trillion by /10000.','Residents pessimism index is a user-defined net-deposit/GDP proxy, not an official survey. It omits funds, wealth management, equities, pensions and housing assets; wealth composition and GDP revisions affect it.','Primary ratio strictly aligns quarter/year-end household balance and GDP TTM/year. Latest monthly net deposit is separately reported; never divide a monthly stock by YTD GDP or extrapolate incomplete 2026 into full-year GDP.','GDP real growth is vendor SUM_SAME (constant-price YTD growth); nominal growth is computed from current-price cumulative levels. Revision comparability must be audited.','Housing changes are secondhand index minus100; 2021 drawdown chains monthly indices, not mixed fixed bases. 2026 housing uses a new base-year system; published monthly relative indices can be chained approximately.','MA60 includes completed T close and creates T+1 signal; snapshot is not an execution record. Hysteresis keeps state in the neutral band; unknown remains unknown.','M2 unavailable release dates are NOT invented: historical state reconstruction explicitly uses conservative next-month15 proxy, not audited PIT publication. Actual present M2 observation is dated by its data period.','No cached numerical fallback silently labelled live. Unpublished survey fields and unsourced listing/rental/debt slots stay null; V2 Shanghai/Beijing debt-growth aliases use verified RMB+FX loan-balance YoY. Public source errors do not abort other modules.','V2 regional balances use RMB+FX values in RMB100million; YoY uses exactly prior same month. Shanghai YTD columns are published stock changes; Shenzhen HTML YTD flows are RMB-only and not comparable to RMB+FX balances. Beijing prior workbook can be legacy XLS.','V2 survey follows the latest official report. Its HTML may only link a PDF; parsed PDF source/method are retained. Latest report may omit home-purchase intention; omission is null, not zero.','No claim of a verified Morgan Stanley proprietary model or proprietary research data; supply-side measures are the public indicators requested by user.']}
  out['incremental_run']={'mode':'incremental' if self.incremental else 'full-refresh','reused_sealed_years':sorted(self.reused_years),'fetched_years':sorted(self.fetched_years)}
  out['housing_collection']=self.series.get('v3_collection_stats',{})
  out['history_update']=update_history(out,self.history_path)
  dest=ROOT/'data/monthly_chen_indicators_latest.json';tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8');os.replace(tmp,dest)
  lines=['# 中国核心城市楼市周期观察：实测快照','',f'截至 {self.asof}；本轮抓取 {self.today}。运行容错完成不代表全部字段可用。', '', '## 本轮可用性','',json.dumps(summary,ensure_ascii=False),'','## 各指标最新实测总表','','|指标|真实值|所属期间|状态|来源 / 口径|','|---|---|---|---|---|']
  for key,r in self.indicators.items():
   v=json.dumps(r['value'],ensure_ascii=False) if isinstance(r['value'],(dict,list)) else ('null' if r['value'] is None else str(round(r['value'],6)) if isinstance(r['value'],float) else str(r['value']))
   source=json.dumps(r['source'],ensure_ascii=False) if isinstance(r['source'],list) else str(r['source'])
   lines.append('|'+ '|'.join(str(x).replace('|','/').replace('\n',' ') for x in [key,v+' '+r['unit'],r['period'],r['status'],source+'; '+r['reason']])+'|')
  lines+=['','## 居民悲观指数：同期间核验','','|年度|余额/GDP期间|居民净存款 万亿元|GDP 万亿元|居净/GDP|状态|','|---|---|---|---|---|---|']
  for row in self.series.get('resident_pessimism_history',[]):lines.append('|'+ '|'.join(str(row.get(k)) for k in ['year','period','net_deposits_trillion','nominal_gdp_trillion','value','status'])+'|')
  lines+=['','## 口径与边界','']+['- '+s for s in out['methodology']]
  lines+=['','## 原始实测请求明细','','|请求|路由|状态|秒数|原始缓存/错误|','|---|---|---|---|---|']
  for p in self.probes:lines.append('|'+ '|'.join(str(p.get(k,'' )).replace('|','/').replace('\n',' ') for k in ['key','route','status','seconds','raw_file' if p['status']=='OK' else 'error'])+'|')
  report=ROOT/('reports/monthly_chen_indicators_snapshot_'+self.asof.replace('-','')+'.md');report.parent.mkdir(exist_ok=True);report.write_text('\n'.join(lines),encoding='utf-8')
  print(json.dumps({'json':str(dest),'snapshot':str(report),'summary':summary},ensure_ascii=False))
  return out
 def run(self):
  # Independent modules; household/GDP calculations wait for both source modules.
  for key,fn in [('macro',self.macro),('households',self.households),('gdp_ratios',self.gdp_and_ratios),('tsf',self.tsf),('official_web',self.official_web),('supplements',self.supplements),('official_v2',self.official_v2),('cih_esf_100',self.cih_esf)]:
   self.safe('module_'+key,fn)
   print('[DONE]',key,flush=True)
  from housing_v3 import housing_history,derived_national_history
  self.safe('module_housing_v3',lambda:housing_history(self))
  derived_national_history(self)
  # Housing-only registry: keep backend market helpers available without issuing market requests.
  for k in list(self.indicators):
   if k.startswith(('index_','mvp_','sh_cyb','sh_minus_cyb')) or k in ['financing_buy_amount','turnover_sh_sz','financing_buy_turnover_ratio']:self.indicators.pop(k)
  return self.finish()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--as-of',default=dt.date.today().isoformat());g=p.add_mutually_exclusive_group();g.add_argument('--incremental',dest='incremental',action='store_true');g.add_argument('--full-refresh',dest='incremental',action='store_false');p.set_defaults(incremental=True);p.add_argument('--history-path');a=p.parse_args();dt.date.fromisoformat(a.as_of)
 Collector(a.as_of,incremental=a.incremental,history_path=a.history_path).run()
if __name__=='__main__':main()
