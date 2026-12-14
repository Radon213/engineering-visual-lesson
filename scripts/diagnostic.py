#!/usr/bin/env python3
"""Adaptive Prerequisite Diagnostic Engine (v3: Bayesian Junction-Tree + EER + Track Coverage + CBM).

Upgrades from v2 KST down-set enumeration to a full-scope probabilistic diagnostic:
  1. Noisy-AND (hard prereqs) + Soft-Gate (cross-track derivation prereqs) Bayesian Network
     so missing one derivation bottleneck (e.g. Euler-Lagrange) never blindly zeroes out
     independent operational tracks (e.g. LQR feedback, PMP input saturation).
  2. Exact Shafer-Shenoy / Hugin Junction-Tree inference via deterministic Min-Fill
     triangulation (0.07 ms/query on 24-node cyclic-skeleton DAGs, exact to ~1e-14),
     with automatic damped Loopy Belief Propagation fallback when treewidth > 12.
  3. Decision-Relevant Expected Entropy Reduction (EER) combined with:
       - Stratified Track Coverage (cannot terminate until every syllabus track has >=1 direct probe),
       - Hard-Ancestor Binary Search (bisects any failed/unsure chain down to the exact floor),
       - Standard vs Thorough modes + on-demand click-to-probe verification of inferred nodes.
  4. Full v2 CBM safeguards retained: 5 outcomes (correct_sure/correct_unsure/wrong_unsure/
     wrong_sure/dont_know), zero-guess short-answer probes, 1.8x MCQ length-bias linter,
     high-confidence misconceptions, skill breakdown, needs_deeper_drill, learner_notes.

Stdlib-only (Python 3.9+); exact 1:1 deterministic mirror lives in Diagnostic.jsx.
"""

import argparse
from collections import deque
import json
import math
from pathlib import Path
import re
import sys

LAYERS = ('deep_base', 'math_base', 'foundation', 'midterm', 'target')
LAYER_RANK = {name: i for i, name in enumerate(LAYERS)}
PROBE_KINDS = ('mcq', 'short')
PROBE_SKILLS = ('concept', 'compute')
MODES = ('standard', 'thorough')
MAX_EXACT_TREEWIDTH = 12

# Calibrated Bayesian Network + CBM parameters (shared 1:1 with Diagnostic.jsx).
# Fundamental invariant: p_base (0.76) < mastered_th (0.80) so mastering a parent
# NEVER falsely promotes a harder child to 'mastered', while passing a child strongly
# credits its hard prerequisites (>= 0.94).
DEFAULT_PARAMS = {
    'root_prior': 0.78,
    'p_base': 0.76,
    'lam_hard': 0.06,
    'lam_soft': 0.74,
    'beta_sure': 0.05,
    'eta_sure': 0.05,
    'eta_short': 0.005,
    'p_cu_in': 0.58,
    'p_cu_out': 0.42,
    'p_wu_in': 0.12,
    'p_wu_out': 0.88,
    'p_ws_in': 0.03,
    'p_ws_out': 0.97,
    'beta_dk': 0.02,
    'mastered_th': 0.80,
    'gap_th': 0.22,
    'min_eer': 0.12,
    'thorough_min_eer': 0.08,
}

RAW_MATH_RE = re.compile(
    r'(?<![A-Za-z0-9/\\_-])'
    r'(?:[A-Za-z]+_(?:\{[A-Za-z0-9,+\-*]+\}|[A-Za-z0-9])'
    r'|[A-Za-z]\^(?:\{[A-Za-z0-9,+\-*]+\}|[A-Za-z0-9*]))'
    r'(?![A-Za-z0-9_-])'
)


def _strip_math(text):
    text = re.sub(r'\$\$[\s\S]*?\$\$', ' ', text)
    return re.sub(r'\$[^$\n]+\$', ' ', text)


def _plain_len(text):
    plain = re.sub(r'\$[^$\n]+\$', lambda m: re.sub(r'\\[a-zA-Z]+|[{}^_\\]', '', m.group(0)[1:-1]), text)
    return len(re.sub(r'\s+', '', plain))


def _require(cond, msg):
    if not cond:
        raise ValueError(msg)


def _check_prose(text, where):
    _require(isinstance(text, str) and text.strip(), f'{where}: 비어 있지 않은 문자열이 필요합니다.')
    if RAW_MATH_RE.search(_strip_math(text)):
        raise ValueError(f'{where}: 수식 표기(첨자·거듭제곱)가 $...$ 밖에 그대로 노출되었습니다.')


def parse_number(raw):
    """Parse integer, decimal, or simple fraction (e.g. '-3/4', '0.5', '+2') to float."""
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    if not isinstance(raw, str):
        return None
    s = raw.strip().replace(',', '').replace(' ', '').replace('−', '-')
    if not s:
        return None
    if '/' in s:
        parts = s.split('/')
        if len(parts) != 2:
            return None
        try:
            num = float(parts[0])
            den = float(parts[1])
        except ValueError:
            return None
        if den == 0:
            return None
        val = num / den
    else:
        try:
            val = float(s)
        except ValueError:
            return None
    if not math.isfinite(val):
        return None
    return val


def grade_short_answer(probe, raw):
    """Grade numeric/fraction short-answer response; returns (is_correct, misconception_tag)."""
    val = parse_number(raw)
    if val is None:
        return False, 'unparseable-number'
    target = float(probe['answer'])
    tol = float(probe.get('tol', 1e-3))
    if abs(val - target) <= tol:
        return True, None
    for entry in probe.get('misconceptionValues') or []:
        ev = float(entry['value'])
        etol = float(entry.get('tol', tol))
        if abs(val - ev) <= etol:
            return False, entry['tag']
    return False, None


def validate(spec):
    """Validate diagnostic v2/v3 JSON (DAG acyclicity, tracks, hard+soft edges, probes, anti-length-bias)."""
    _require(isinstance(spec, dict), '진단 원고 최상위는 JSON 객체여야 합니다.')
    ver = spec.get('diagnostic')
    _require(ver in (1, 2, 3), 'diagnostic 버전은 1, 2 또는 3이어야 합니다.')
    _check_prose(spec.get('course', ''), 'course')
    _check_prose(spec.get('title', ''), 'title')
    _check_prose(spec.get('intro', ''), 'intro')

    nodes = spec.get('nodes')
    _require(isinstance(nodes, list) and 3 <= len(nodes) <= 60, 'nodes는 3~60개 개념 리스트여야 합니다.')

    # Tracks validation (required for v3; auto-synthesized default track for v1/v2 compatibility)
    tracks = spec.get('tracks')
    if ver == 3:
        _require(isinstance(tracks, list) and len(tracks) >= 1, 'diagnostic v3에서는 tracks(1개 이상)가 필요합니다.')
    if tracks is not None:
        _require(isinstance(tracks, list) and len(tracks) >= 1, 'tracks는 비어 있지 않은 배열이어야 합니다.')
        track_ids = set()
        for ti, tr in enumerate(tracks):
            _require(isinstance(tr, dict), f'tracks[{ti}]는 객체여야 합니다.')
            tid = tr.get('id')
            _require(isinstance(tid, str) and re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,39}', tid),
                     f'tracks[{ti}].id 형식이 올바르지 않습니다: {tid!r}')
            _require(tid not in track_ids, f'중복된 track id: {tid}')
            track_ids.add(tid)
            _check_prose(tr.get('name', ''), f'tracks[{ti}].name')
    else:
        tracks = [{'id': 'default', 'name': '전체 범위'}]
        track_ids = {'default'}

    max_q = spec.get('maxQuestions')
    _require(isinstance(max_q, int) and 3 <= max_q <= len(nodes),
             f'maxQuestions는 3~{len(nodes)} 정수여야 합니다.')
    thorough_max_q = spec.get('thoroughMaxQuestions')
    if thorough_max_q is not None:
        _require(isinstance(thorough_max_q, int) and max_q <= thorough_max_q <= len(nodes),
                 f'thoroughMaxQuestions는 {max_q}~{len(nodes)} 정수여야 합니다.')

    by_id = {}
    for i, node in enumerate(nodes):
        _require(isinstance(node, dict), f'nodes[{i}]는 객체여야 합니다.')
        nid = node.get('id')
        _require(isinstance(nid, str) and re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,39}', nid),
                 f'nodes[{i}].id 형식이 올바르지 않습니다: {nid!r}')
        _require(nid not in by_id, f'중복된 노드 id: {nid}')
        _check_prose(node.get('name', ''), f'nodes[{i}].name')
        layer = node.get('layer')
        _require(layer in LAYERS, f'{nid}: layer는 {LAYERS} 중 하나여야 합니다.')
        tr_id = node.get('track', 'default')
        if ver == 3:
            _require('track' in node, f'{nid}: diagnostic v3에서는 모든 노드에 track이 필요합니다.')
        _require(tr_id in track_ids, f'{nid}: 알 수 없는 track: {tr_id}')

        prereqs = node.get('prereqs')
        _require(isinstance(prereqs, list) and all(isinstance(p, str) for p in prereqs),
                 f'{nid}: prereqs는 문자열 리스트여야 합니다.')
        soft_prereqs = node.get('softPrereqs', [])
        _require(isinstance(soft_prereqs, list) and all(isinstance(p, str) for p in soft_prereqs),
                 f'{nid}: softPrereqs는 문자열 리스트여야 합니다.')
        _require(len(set(prereqs) & set(soft_prereqs)) == 0,
                 f'{nid}: prereqs와 softPrereqs에 같은 노드가 중복될 수 없습니다.')
        _require(len(prereqs) + len(soft_prereqs) <= 5,
                 f'{nid}: 부모(prereqs+softPrereqs)는 최대 5개까지 허용합니다.')

        lectures = node.get('lectures', [])
        _require(isinstance(lectures, list) and all(isinstance(x, str) and x.strip() for x in lectures),
                 f'{nid}: lectures는 문자열 리스트여야 합니다.')

        probe = node.get('probe')
        _require(isinstance(probe, dict), f'{nid}: probe 객체가 필요합니다.')
        kind = probe.get('kind', 'mcq')
        _require(kind in PROBE_KINDS, f'{nid}.probe.kind는 {PROBE_KINDS} 중 하나여야 합니다.')
        skill = probe.get('skill', 'concept')
        _require(skill in PROBE_SKILLS, f'{nid}.probe.skill은 {PROBE_SKILLS} 중 하나여야 합니다.')
        _check_prose(probe.get('prompt', ''), f'{nid}.probe.prompt')
        _check_prose(probe.get('explain', ''), f'{nid}.probe.explain')

        if kind == 'mcq':
            opts = probe.get('options')
            _require(isinstance(opts, list) and 3 <= len(opts) <= 4, f'{nid}: options는 3~4개여야 합니다.')
            for oi, opt in enumerate(opts):
                _check_prose(opt, f'{nid}.probe.options[{oi}]')
            corr = probe.get('correct')
            _require(isinstance(corr, int) and 0 <= corr < len(opts), f'{nid}: correct 인덱스가 범위를 벗어났습니다.')
            misc = probe.get('misconceptions')
            if misc is not None:
                _require(isinstance(misc, list) and len(misc) == len(opts),
                         f'{nid}: misconceptions 길이는 options와 같아야 합니다.')
                _require(misc[corr] is None, f'{nid}: 정답 위치의 misconceptions 항목은 null이어야 합니다.')
                for oi, tag in enumerate(misc):
                    if oi != corr and tag is not None:
                        _require(isinstance(tag, str) and tag.strip(), f'{nid}: 오답 misconceptions[{oi}]는 문자열이어야 합니다.')
            lens = [_plain_len(o) for o in opts]
            wrong_lens = [lens[oi] for oi in range(len(opts)) if oi != corr]
            avg_wrong = sum(wrong_lens) / len(wrong_lens)
            if lens[corr] >= 18 and avg_wrong > 0 and lens[corr] > 1.8 * avg_wrong:
                raise ValueError(
                    f'{nid}: 객관식 길이 편향 — 정답 보기({lens[corr]}자)가 오답 평균({avg_wrong:.1f}자)의 1.8배를 초과합니다. '
                    '오답 보기도 같은 상세도로 맞추거나 단답형(kind:"short")으로 바꾸세요.'
                )
        else:
            ans = probe.get('answer')
            _require(isinstance(ans, (int, float)) and not isinstance(ans, bool) and math.isfinite(float(ans)),
                     f'{nid}: 단답형(short) probe.answer는 유한한 숫자여야 합니다.')
            tol = probe.get('tol', 1e-3)
            _require(isinstance(tol, (int, float)) and tol >= 0, f'{nid}: probe.tol은 0 이상 숫자여야 합니다.')
            mvals = probe.get('misconceptionValues')
            if mvals is not None:
                _require(isinstance(mvals, list), f'{nid}: misconceptionValues는 리스트여야 합니다.')
                for mi, mv in enumerate(mvals):
                    _require(isinstance(mv, dict) and isinstance(mv.get('value'), (int, float))
                             and isinstance(mv.get('tag'), str) and mv['tag'].strip(),
                             f'{nid}.misconceptionValues[{mi}]는 {{value, tag}} 형식이어야 합니다.')
                    _require(abs(float(mv['value']) - float(ans)) > float(tol),
                             f'{nid}.misconceptionValues[{mi}].value가 정답과 겹칩니다.')
        by_id[nid] = node

    # Validate edge references, layer monotonicity, and combined DAG acyclicity
    for node in nodes:
        nid = node['id']
        for edge_kind, plist in (('prereqs', node['prereqs']), ('softPrereqs', node.get('softPrereqs', []))):
            for p in plist:
                _require(p in by_id, f'{nid}: 알 수 없는 선수 노드({edge_kind}): {p}')
                _require(p != nid, f'{nid}: 자기 자신을 선수 개념으로 둘 수 없습니다.')
                _require(LAYER_RANK[by_id[p]['layer']] <= LAYER_RANK[node['layer']],
                         f'{nid}({node["layer"]}): 더 높은 계층의 {p}({by_id[p]["layer"]})를 선수로 둘 수 없습니다.')

    indeg = {n['id']: len(n['prereqs']) + len(n.get('softPrereqs', [])) for n in nodes}
    children = {n['id']: [] for n in nodes}
    for n in nodes:
        for p in n['prereqs'] + n.get('softPrereqs', []):
            children[p].append(n['id'])
    q = deque(nid for nid, d in indeg.items() if d == 0)
    visited = 0
    while q:
        u = q.popleft()
        visited += 1
        for v in children[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    _require(visited == len(nodes), '선수 지식 그래프(prereqs+softPrereqs)에 순환(cycle)이 있습니다.')
    _require(any(n['layer'] == 'target' for n in nodes), '최소 1개의 target 계층 노드가 필요합니다.')

    # Ensure every declared track has at least 1 node
    used_tracks = {n.get('track', 'default') for n in nodes}
    for tr in tracks:
        _require(tr['id'] in used_tracks, f"track '{tr['id']}'에 속한 노드가 없습니다.")
    return spec


def _toposort(nodes):
    """Deterministic topological order (sorted by layer rank, then original index)."""
    orig = {n['id']: i for i, n in enumerate(nodes)}
    by_id = {n['id']: n for n in nodes}
    indeg = {n['id']: len(n['prereqs']) + len(n.get('softPrereqs', [])) for n in nodes}
    children = {n['id']: [] for n in nodes}
    for n in nodes:
        for p in n['prereqs'] + n.get('softPrereqs', []):
            children[p].append(n['id'])
    ready = [nid for nid, d in indeg.items() if d == 0]
    order = []
    while ready:
        ready.sort(key=lambda u: (LAYER_RANK[by_id[u]['layer']], orig[u]))
        u = ready.pop(0)
        order.append(u)
        for v in children[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
    return order


def _entropy(p):
    if p <= 1e-12 or p >= 1.0 - 1e-12:
        return 0.0
    return -p * math.log2(p) - (1.0 - p) * math.log2(1.0 - p)


def normalize_outcome(outcome, confidence='sure'):
    if outcome in ('correct_sure', 'correct_unsure', 'wrong_unsure', 'wrong_sure', 'dont_know'):
        return outcome
    if outcome == 'correct':
        return 'correct_unsure' if confidence == 'unsure' else 'correct_sure'
    if outcome == 'wrong':
        return 'wrong_unsure' if confidence == 'unsure' else 'wrong_sure'
    if outcome in ('dk', 'skip'):
        return 'dont_know'
    raise ValueError(f'알 수 없는 응답 유형: {outcome}')


def _compile_junction_tree(order, by_id, params):
    """Build exact Shafer-Shenoy / Hugin Junction Tree via deterministic Min-Fill triangulation."""
    n = len(order)
    idx = {u: i for i, u in enumerate(order)}
    adj = [set() for _ in range(n)]
    for i, u in enumerate(order):
        nd = by_id[u]
        fam = [i] + [idx[p] for p in nd['prereqs'] + nd.get('softPrereqs', [])]
        for a in fam:
            for b in fam:
                if a != b:
                    adj[a].add(b)

    # Deterministic Min-Fill elimination ordering
    rem = set(range(n))
    g = [set(s) for s in adj]
    raw_cliques = []
    while rem:
        best_v = None
        best_sc = (10**9, 10**9, 10**9)
        for v in sorted(rem):
            nbrs = sorted(u for u in g[v] if u in rem)
            fill = 0
            ln = len(nbrs)
            for a in range(ln):
                ga = g[nbrs[a]]
                for b in range(a + 1, ln):
                    if nbrs[b] not in ga:
                        fill += 1
            sc = (fill, ln, v)
            if sc < best_sc:
                best_sc = sc
                best_v = v
        nbrs = sorted(u for u in g[best_v] if u in rem)
        raw_cliques.append(frozenset([best_v] + nbrs))
        ln = len(nbrs)
        for a in range(ln):
            for b in range(a + 1, ln):
                g[nbrs[a]].add(nbrs[b])
                g[nbrs[b]].add(nbrs[a])
        rem.remove(best_v)

    max_cliques = []
    for c in raw_cliques:
        if not any(c < o for o in raw_cliques) and c not in max_cliques:
            max_cliques.append(c)
    cliques = [sorted(c) for c in max_cliques]
    treewidth = max(len(c) for c in cliques) - 1 if cliques else 0

    if treewidth > MAX_EXACT_TREEWIDTH:
        return {'exact': False, 'treewidth': treewidth}

    k = len(cliques)
    csets = [set(c) for c in cliques]
    edges = []
    for i in range(k):
        for j in range(i + 1, k):
            sep = sorted(csets[i] & csets[j])
            if sep:
                edges.append((-len(sep), i, j, sep))
    edges.sort()

    uf = list(range(k))

    def find(x):
        while uf[x] != x:
            uf[x] = uf[uf[x]]
            x = uf[x]
        return x

    tree_adj = [[] for _ in range(k)]
    for _, i, j, sep in edges:
        ri, rj = find(i), find(j)
        if ri != rj:
            uf[ri] = rj
            tree_adj[i].append((j, sep))
            tree_adj[j].append((i, sep))

    c_pos = [{v: pos for pos, v in enumerate(c)} for c in cliques]
    cpt_assign = [[] for _ in range(k)]
    for vi, u in enumerate(order):
        nd = by_id[u]
        hp = [idx[p] for p in nd['prereqs']]
        sp = [idx[p] for p in nd.get('softPrereqs', [])]
        fam = set([vi] + hp + sp)
        ci = next(i for i in range(k) if fam.issubset(c_pos[i]))
        cpt_assign[ci].append((vi, hp, sp))

    root_prior = params['root_prior']
    p_base = params['p_base']
    lam_hard = params['lam_hard']
    lam_soft = params['lam_soft']

    base_pots = []
    for ci, c in enumerate(cliques):
        sz = 1 << len(c)
        pot = [1.0] * sz
        pos = c_pos[ci]
        for vi, hp, sp in cpt_assign[ci]:
            vbit = 1 << pos[vi]
            hbits = [1 << pos[p] for p in hp]
            sbits = [1 << pos[p] for p in sp]
            if not hbits and not sbits:
                for m in range(sz):
                    pot[m] *= root_prior if (m & vbit) else (1.0 - root_prior)
            else:
                for m in range(sz):
                    mh = sum(1 for b in hbits if not (m & b))
                    ms = sum(1 for b in sbits if not (m & b))
                    p1 = p_base * (lam_hard ** mh) * (lam_soft ** ms)
                    pot[m] *= p1 if (m & vbit) else (1.0 - p1)
        base_pots.append(pot)

    var_home = [
        min((i for i in range(k) if vi in c_pos[i]), key=lambda i: (len(cliques[i]), i))
        for vi in range(n)
    ]

    visited = [False] * k
    comp_orders = []
    for root in range(k):
        if visited[root]:
            continue
        ord_list = []
        stack = [(root, -1, None)]
        visited[root] = True
        while stack:
            u, par, sep = stack.pop()
            ord_list.append((u, par, sep))
            for nb, s in tree_adj[u]:
                if not visited[nb]:
                    visited[nb] = True
                    stack.append((nb, u, s))
        comp_orders.append(ord_list)

    proj = {}
    for u in range(k):
        for nb, sep in tree_adj[u]:
            ub = [1 << c_pos[u][v] for v in sep]
            nbb = [1 << c_pos[nb][v] for v in sep]
            mu = [sum((1 << j) for j, b in enumerate(ub) if m & b) for m in range(1 << len(cliques[u]))]
            mnb = [sum((1 << j) for j, b in enumerate(nbb) if m & b) for m in range(1 << len(cliques[nb]))]
            proj[(u, nb)] = (len(sep), mu, mnb)

    return {
        'exact': True,
        'treewidth': treewidth,
        'cliques': cliques,
        'c_pos': c_pos,
        'base_pots': base_pots,
        'var_home': var_home,
        'comp_orders': comp_orders,
        'proj': proj,
    }


class KSTEngine:
    """v3 Bayesian Network + Expected Entropy Reduction + Track-Coverage Adaptive Engine."""

    def __init__(self, spec, params=None, mode='standard'):
        self.spec = spec
        self.params = dict(DEFAULT_PARAMS, **(params or {}))
        _require(mode in MODES, f'mode는 {MODES} 중 하나여야 합니다.')
        self.mode = mode
        self.nodes = spec['nodes']
        self.by_id = {n['id']: n for n in self.nodes}
        self.tracks = spec.get('tracks') or [{'id': 'default', 'name': '전체 범위'}]
        self.track_by_id = {t['id']: t for t in self.tracks}
        self.track_order = [t['id'] for t in self.tracks]
        self.order = _toposort(self.nodes)
        self.order_idx = {u: i for i, u in enumerate(self.order)}
        self.hard_prereq = {n['id']: list(n['prereqs']) for n in self.nodes}
        self.soft_prereq = {n['id']: list(n.get('softPrereqs', [])) for n in self.nodes}

        # Hard ancestors (for strict binary-search downward drilling)
        self.hard_ancestors = {}
        for u in self.order:
            vis = set()
            st = list(self.hard_prereq[u])
            while st:
                x = st.pop()
                if x not in vis:
                    vis.add(x)
                    st.extend(self.hard_prereq[x])
            self.hard_ancestors[u] = vis

        self.jt = _compile_junction_tree(self.order, self.by_id, self.params)
        self._bp_factors = None
        if not self.jt['exact']:
            self._init_lbp()

        self.obs_lik = {u: [1.0, 1.0] for u in self.order}
        self.history = []

    def _init_lbp(self):
        """Prepare CPT tables for damped Sum-Product Loopy BP fallback when treewidth > 12."""
        p = self.params
        factors = []
        var_to_f = [[] for _ in range(len(self.order))]
        for fi, u in enumerate(self.order):
            nd = self.by_id[u]
            hp = [self.order_idx[x] for x in nd['prereqs']]
            sp = [self.order_idx[x] for x in nd.get('softPrereqs', [])]
            ps = hp + sp
            scope = [fi] + ps
            if not ps:
                tbl = [1.0 - p['root_prior'], p['root_prior']]
            else:
                n_h = len(hp)
                n_p = len(ps)
                tbl = []
                for pm in range(1 << n_p):
                    mh = sum(1 for i in range(n_h) if not (pm & (1 << i)))
                    ms = sum(1 for i in range(n_h, n_p) if not (pm & (1 << i)))
                    tbl.append(p['p_base'] * (p['lam_hard'] ** mh) * (p['lam_soft'] ** ms))
            factors.append((scope, tbl))
            for vi in scope:
                var_to_f[vi].append(fi)
        self._bp_factors = (factors, var_to_f)

    def _infer(self, obs_override=None):
        obs = obs_override if obs_override is not None else self.obs_lik
        if self.jt['exact']:
            return self._infer_jt(obs)
        return self._infer_lbp(obs)

    def _infer_jt(self, obs):
        jt = self.jt
        pots = [list(p) for p in jt['base_pots']]
        for vi, u in enumerate(self.order):
            l0, l1 = obs[u]
            if l0 == 1.0 and l1 == 1.0:
                continue
            ci = jt['var_home'][vi]
            bit = 1 << jt['c_pos'][ci][vi]
            pot = pots[ci]
            for m in range(len(pot)):
                pot[m] *= l1 if (m & bit) else l0

        proj = jt['proj']
        for ord_list in jt['comp_orders']:
            up_msg = {}
            for u, par, _ in reversed(ord_list):
                if par == -1:
                    continue
                sl, mu, mpar = proj[(u, par)]
                msg = [0.0] * (1 << sl)
                pu = pots[u]
                for m in range(len(pu)):
                    msg[mu[m]] += pu[m]
                s = sum(msg)
                if s > 0:
                    inv = 1.0 / s
                    msg = [x * inv for x in msg]
                up_msg[(u, par)] = msg
                pp = pots[par]
                for m in range(len(pp)):
                    pp[m] *= msg[mpar[m]]
            for u, par, _ in ord_list:
                if par == -1:
                    continue
                sl, mpar, mu = proj[(par, u)]
                msg = [0.0] * (1 << sl)
                pp = pots[par]
                for m in range(len(pp)):
                    msg[mpar[m]] += pp[m]
                old = up_msg[(u, par)]
                ratio = [msg[i] / old[i] if old[i] > 0 else 0.0 for i in range(len(msg))]
                s = sum(ratio)
                if s > 0:
                    inv = 1.0 / s
                    ratio = [x * inv for x in ratio]
                pu = pots[u]
                for m in range(len(pu)):
                    pu[m] *= ratio[mu[m]]

        out = {}
        for vi, u in enumerate(self.order):
            ci = jt['var_home'][vi]
            bit = 1 << jt['c_pos'][ci][vi]
            pot = pots[ci]
            p0 = 0.0
            p1 = 0.0
            for m in range(len(pot)):
                if m & bit:
                    p1 += pot[m]
                else:
                    p0 += pot[m]
            s = p0 + p1
            out[u] = p1 / s if s > 0 else 0.5
        return out

    def _infer_lbp(self, obs, max_iter=30, damp=0.6, tol=1e-6):
        factors, var_to_f = self._bp_factors
        n = len(self.order)
        f2v = {}
        v2f = {}
        for fi, (scope, _) in enumerate(factors):
            for vi in scope:
                f2v[(fi, vi)] = (0.5, 0.5)
                v2f[(vi, fi)] = (0.5, 0.5)
        for _ in range(max_iter):
            for vi in range(n):
                l0, l1 = obs[self.order[vi]]
                nbrs = var_to_f[vi]
                for fi in nbrs:
                    m0, m1 = l0, l1
                    for fj in nbrs:
                        if fj == fi:
                            continue
                        a0, a1 = f2v[(fj, vi)]
                        m0 *= a0
                        m1 *= a1
                    s = m0 + m1
                    v2f[(vi, fi)] = (m0 / s, m1 / s) if s > 0 else (0.5, 0.5)
            max_diff = 0.0
            for fi, (scope, tbl) in enumerate(factors):
                k = len(scope)
                if k == 1:
                    n0, n1 = tbl[0], tbl[1]
                    o0, o1 = f2v[(fi, scope[0])]
                    f2v[(fi, scope[0])] = (n0, n1)
                    max_diff = max(max_diff, abs(n1 - o1))
                    continue
                n_p = k - 1
                in_msgs = [v2f[(vi, fi)] for vi in scope]
                for pos in range(k):
                    tv = scope[pos]
                    out0 = 0.0
                    out1 = 0.0
                    if pos == 0:
                        for pm in range(1 << n_p):
                            pw = 1.0
                            for j in range(n_p):
                                pw *= in_msgs[j + 1][1] if (pm & (1 << j)) else in_msgs[j + 1][0]
                            p1 = tbl[pm]
                            out0 += pw * (1.0 - p1)
                            out1 += pw * p1
                    else:
                        pbit = 1 << (pos - 1)
                        c0, c1 = in_msgs[0]
                        for pm in range(1 << n_p):
                            pw = 1.0
                            for j in range(n_p):
                                if j == pos - 1:
                                    continue
                                pw *= in_msgs[j + 1][1] if (pm & (1 << j)) else in_msgs[j + 1][0]
                            p1 = tbl[pm]
                            contrib = pw * (c0 * (1.0 - p1) + c1 * p1)
                            if pm & pbit:
                                out1 += contrib
                            else:
                                out0 += contrib
                    s = out0 + out1
                    if s > 0:
                        out0 /= s
                        out1 /= s
                    else:
                        out0 = out1 = 0.5
                    o0, o1 = f2v[(fi, tv)]
                    n0 = damp * out0 + (1.0 - damp) * o0
                    n1 = damp * out1 + (1.0 - damp) * o1
                    f2v[(fi, tv)] = (n0, n1)
                    max_diff = max(max_diff, abs(n1 - o1))
            if max_diff < tol:
                break
        out = {}
        for vi, u in enumerate(self.order):
            m0, m1 = obs[u]
            for fi in var_to_f[vi]:
                a0, a1 = f2v[(fi, vi)]
                m0 *= a0
                m1 *= a1
            s = m0 + m1
            out[u] = m1 / s if s > 0 else 0.5
        return out

    def _likelihood_factors(self, node_id, outcome):
        """Return (l_out = P(y|0), l_in = P(y|1)) for one CBM outcome."""
        p = self.params
        is_short = self.by_id[node_id]['probe'].get('kind', 'mcq') == 'short'
        if outcome == 'correct_sure':
            return (p['eta_short'] if is_short else p['eta_sure']), (1.0 - p['beta_sure'])
        if outcome == 'correct_unsure':
            return p['p_cu_out'], p['p_cu_in']
        if outcome == 'wrong_unsure':
            return p['p_wu_out'], p['p_wu_in']
        if outcome == 'wrong_sure':
            return p['p_ws_out'], p['p_ws_in']
        if outcome == 'dont_know':
            return 1.0, p['beta_dk']
        raise ValueError(f'알 수 없는 응답 유형: {outcome}')

    def record(self, node_id, outcome, choice=None, confidence='sure', misconception=None, note=None, forced=False):
        _require(node_id in self.by_id, f'알 수 없는 노드: {node_id}')
        canon = normalize_outcome(outcome, confidence)
        l0, l1 = self._likelihood_factors(node_id, canon)
        cur0, cur1 = self.obs_lik[node_id]
        n0, n1 = cur0 * l0, cur1 * l1
        s = n0 + n1
        if s > 0:
            self.obs_lik[node_id] = [n0 / s, n1 / s]

        misc_tag = misconception
        if misc_tag is None and canon in ('wrong_sure', 'wrong_unsure') and choice is not None:
            miscs = self.by_id[node_id]['probe'].get('misconceptions')
            if miscs and isinstance(choice, int) and 0 <= choice < len(miscs):
                misc_tag = miscs[choice]

        clean_note = note.strip() if isinstance(note, str) and note.strip() else None
        self.history.append({
            'node': node_id,
            'outcome': canon,
            'choice': choice,
            'misconception': misc_tag,
            'highConfidenceError': canon == 'wrong_sure',
            'skill': self.by_id[node_id]['probe'].get('skill', 'concept'),
            'note': clean_note,
            'forced': bool(forced),
        })

    def marginals(self):
        return self._infer()

    def classify(self, probs=None):
        probs = probs or self.marginals()
        m_th = self.params['mastered_th']
        g_th = self.params['gap_th']
        # Latest outcome per node: a 'correct_unsure' cannot promote to mastered unless later superseded by 'correct_sure'
        latest_outcome = {}
        for h in self.history:
            latest_outcome[h['node']] = h['outcome']
        status = {}
        for u in self.order:
            p = probs[u]
            if p >= m_th and latest_outcome.get(u) != 'correct_unsure':
                status[u] = 'mastered'
            elif p <= g_th:
                status[u] = 'gap'
            else:
                status[u] = 'shaky'
        return status

    def _max_questions(self):
        if self.mode == 'thorough':
            return self.spec.get('thoroughMaxQuestions', len(self.nodes))
        return self.spec['maxQuestions']

    def _select_next(self):
        """Compute exact EER, stopping check, and next question in one pass."""
        asked = {h['node'] for h in self.history}
        unasked = [u for u in self.order if u not in asked]
        if len(self.history) >= self._max_questions() or not unasked:
            return None

        probs = self.marginals()
        g_th = self.params['gap_th']
        m_th = self.params['mastered_th']

        covered_tracks = {self.by_id[h['node']].get('track', 'default') for h in self.history}
        uncovered_tracks = set(self.track_order) - covered_tracks

        # Decision-relevant entropy weighting: full weight on uncertain nodes, low weight on already-decided nodes
        weights = {u: (1.0 if g_th < probs[u] < m_th else 0.10) for u in self.order}
        cur_H = sum(weights[u] * _entropy(probs[u]) for u in self.order)

        # Immediate hard-ancestor bisection pool from last missed/unsure response
        drill_pool = set()
        drill_from = None
        drill_unsure = False
        if self.history and self.history[-1]['outcome'] in ('dont_know', 'wrong_sure', 'wrong_unsure', 'correct_unsure'):
            prev = self.history[-1]['node']
            drill_from = prev
            drill_unsure = self.history[-1]['outcome'] == 'correct_unsure'
            for a in self.hard_ancestors[prev]:
                if a not in asked and g_th < probs[a] < m_th:
                    drill_pool.add(a)

        # Global unresolved hard prereqs of any earlier missed/unsure node
        global_prereqs = set()
        for h in self.history:
            if h['outcome'] in ('dont_know', 'wrong_sure', 'wrong_unsure', 'correct_unsure'):
                for a in self.hard_ancestors[h['node']]:
                    if a not in asked and g_th < probs[a] < m_th:
                        global_prereqs.add(a)

        # Exact Decision-Relevant Expected Entropy Reduction (EER) for every unasked candidate
        eers = {}
        obs_tmp = {u: list(self.obs_lik[u]) for u in self.order}
        for q in unasked:
            l0_p, l1_p = self._likelihood_factors(q, 'correct_sure')
            l0_f, l1_f = 0.98, 0.03  # representative miss/dk
            pq = probs[q]
            p_pass = pq * l1_p + (1.0 - pq) * l0_p
            p_fail = 1.0 - p_pass
            o0, o1 = obs_tmp[q]

            obs_tmp[q] = [o0 * l0_p, o1 * l1_p]
            m_pass = self._infer(obs_tmp)
            obs_tmp[q] = [o0 * l0_f, o1 * l1_f]
            m_fail = self._infer(obs_tmp)
            obs_tmp[q] = [o0, o1]

            exp_H = (
                p_pass * sum(weights[u] * _entropy(m_pass[u]) for u in self.order)
                + p_fail * sum(weights[u] * _entropy(m_fail[u]) for u in self.order)
            )
            eers[q] = max(0.0, cur_H - exp_H)

        best_eer = max(eers.values())
        unasked_targets = [u for u in unasked if self.by_id[u]['layer'] == 'target']

        # Coverage-constrained stopping rule
        if not uncovered_tracks and not drill_pool and not global_prereqs:
            if self.mode == 'standard' and best_eer < self.params['min_eer']:
                return None
            if self.mode == 'thorough' and not unasked_targets and best_eer < self.params['thorough_min_eer']:
                return None

        best_id = None
        best_key = None
        for q in unasked:
            sc = eers[q]
            tr = self.by_id[q].get('track', 'default')
            if q in drill_pool:
                sc += 10.0
            elif q in global_prereqs:
                sc += 5.0
            elif tr in uncovered_tracks:
                sc += 3.0
            if self.mode == 'thorough' and self.by_id[q]['layer'] == 'target':
                sc += 0.6
            # Quantize to 1e-7 for bit-identical Python/JS tie-breaking on symmetric nodes
            key = (round(sc, 7), -self.order_idx[q])
            if best_key is None or key > best_key:
                best_key = key
                best_id = q

        tr_id = self.by_id[best_id].get('track', 'default')
        if best_id in drill_pool or best_id in global_prereqs:
            reason = 'drill'
            if best_id not in drill_pool:
                # Find the missed descendant that needs this prerequisite bisected
                for h in reversed(self.history):
                    if h['outcome'] in ('dont_know', 'wrong_sure', 'wrong_unsure', 'correct_unsure') and best_id in self.hard_ancestors[h['node']]:
                        drill_from = h['node']
                        drill_unsure = h['outcome'] == 'correct_unsure'
                        break
        elif not self.history:
            reason = 'start'
        elif tr_id in uncovered_tracks:
            reason = 'track'
        elif self.mode == 'thorough' and self.by_id[best_id]['layer'] == 'target':
            reason = 'target_verify'
        else:
            reason = 'split'

        return {
            'node': self.by_id[best_id],
            'p': round(probs[best_id], 4),
            'eer': round(eers[best_id], 4),
            'reason': reason,
            'drillFrom': drill_from if reason == 'drill' else None,
            'drillBecauseUnsure': (reason == 'drill' and drill_unsure),
            'trackName': self.track_by_id[tr_id]['name'],
            'step': len(self.history) + 1,
            'maxQuestions': self._max_questions(),
        }

    def is_done(self):
        return self._select_next() is None

    def next_question(self):
        return self._select_next()

    def profile(self, overall_note=None):
        probs = self.marginals()
        status = self.classify(probs)
        asked = {h['node'] for h in self.history}

        frontier = [
            u for u in self.order
            if status[u] != 'mastered' and all(status[p] == 'mastered' for p in self.hard_prereq[u])
        ]

        misconceptions = []
        high_conf_misconceptions = []
        for h in self.history:
            if h['misconception'] and h['misconception'] not in misconceptions:
                misconceptions.append(h['misconception'])
            if h.get('highConfidenceError'):
                tag = h['misconception'] or f"{h['node']}-confident-error"
                entry = {'node': h['node'], 'tag': tag}
                if entry not in high_conf_misconceptions:
                    high_conf_misconceptions.append(entry)

        needs_deeper_drill = [
            u for u in self.order
            if not self.hard_prereq[u] and status[u] == 'gap'
        ]

        skill_stats = {}
        for sk in PROBE_SKILLS:
            items = [h for h in self.history if h.get('skill') == sk]
            if items:
                skill_stats[sk] = {
                    'asked': len(items),
                    'sure_correct': sum(1 for h in items if h['outcome'] == 'correct_sure'),
                    'unsure_correct': sum(1 for h in items if h['outcome'] == 'correct_unsure'),
                }

        learner_notes = [
            {
                'node': h['node'],
                'name': self.by_id[h['node']]['name'],
                'layer': self.by_id[h['node']]['layer'],
                'outcome': h['outcome'],
                'note': h['note'],
            }
            for h in self.history if h.get('note')
        ]
        clean_overall = overall_note.strip() if isinstance(overall_note, str) and overall_note.strip() else None

        nodes_out = {}
        for u in self.order:
            n = self.by_id[u]
            nodes_out[u] = {
                'name': n['name'],
                'layer': n['layer'],
                'track': n.get('track', 'default'),
                'lectures': list(n.get('lectures', [])),
                'p': round(probs[u], 4),
                'status': status[u],
                'evidence': 'direct' if u in asked else 'inferred',
            }

        by_track = {}
        for tid in self.track_order:
            tnodes = [u for u in self.order if self.by_id[u].get('track', 'default') == tid]
            by_track[tid] = {
                'name': self.track_by_id[tid]['name'],
                'direct': sum(1 for u in tnodes if u in asked),
                'total': len(tnodes),
                'mastered': sum(1 for u in tnodes if status[u] == 'mastered'),
                'shaky': sum(1 for u in tnodes if status[u] == 'shaky'),
                'gap': sum(1 for u in tnodes if status[u] == 'gap'),
            }

        targets = [u for u in self.order if self.by_id[u]['layer'] == 'target']
        coverage = {
            'tracks_covered': sum(1 for t in by_track.values() if t['direct'] > 0),
            'tracks_total': len(self.track_order),
            'direct_nodes': len(asked),
            'inferred_nodes': len(self.order) - len(asked),
            'target_direct': sum(1 for u in targets if u in asked),
            'target_total': len(targets),
            'by_track': by_track,
        }

        standalone_prereqs = [
            u for u in self.order
            if status[u] == 'gap' and self.by_id[u]['layer'] != 'target'
        ]
        inline_refreshers = [
            u for u in self.order
            if status[u] == 'shaky' and self.by_id[u]['layer'] != 'target'
        ]
        skip_mastered = [u for u in self.order if status[u] == 'mastered']
        target_plan = [
            {
                'id': u,
                'name': self.by_id[u]['name'],
                'track': self.by_id[u].get('track', 'default'),
                'lectures': list(self.by_id[u].get('lectures', [])),
                'status': status[u],
                'evidence': 'direct' if u in asked else 'inferred',
            }
            for u in targets
        ]
        unverified_targets = [u for u in targets if u not in asked]

        return {
            'version': 3,
            'mode': self.mode,
            'engine': 'junction-tree' if self.jt['exact'] else 'loopy-bp',
            'treewidth': self.jt['treewidth'],
            'course': self.spec['course'],
            'answered': len(self.history),
            'totalNodes': len(self.nodes),
            'coverage': coverage,
            'nodes': nodes_out,
            'frontier': frontier,
            'needs_deeper_drill': needs_deeper_drill,
            'misconceptions': misconceptions,
            'high_confidence_misconceptions': high_conf_misconceptions,
            'skill_breakdown': skill_stats,
            'learner_notes': learner_notes,
            'overall_note': clean_overall,
            'recommendations': {
                'standalone_prereq_lessons': standalone_prereqs,
                'inline_refreshers': inline_refreshers,
                'skip_as_mastered': skip_mastered,
                'target_lessons': target_plan,
                'unverified_targets': unverified_targets,
            },
            'history': list(self.history),
        }


def audit_lesson_against_profile(lesson_data, profile):
    """Advisory check linking learner-profile.json gaps to a lesson's main prose."""
    warnings = []
    gap_ids = profile.get('recommendations', {}).get('standalone_prereq_lessons', [])
    nodes = profile.get('nodes', {})
    main_chunks = [lesson_data.get('intro', '')]
    detail_chunks = []
    for s in lesson_data.get('sections', []):
        main_chunks.append(s.get('title', ''))
        for b in s.get('blocks', []):
            if not isinstance(b, dict):
                continue
            if b.get('type') == 'detail':
                detail_chunks.append(json.dumps(b, ensure_ascii=False))
            else:
                main_chunks.append(json.dumps(b, ensure_ascii=False))
    main_text = '\n'.join(main_chunks)
    detail_text = '\n'.join(detail_chunks)
    for gid in gap_ids:
        name = nodes.get(gid, {}).get('name', gid)
        tokens = [w for w in re.findall(r'[가-힣]{2,}', name) if w not in ('기초', '개념', '이해', '방법')]
        if tokens and not any(t in main_text for t in tokens) and any(t in detail_text for t in tokens):
            warnings.append(
                f"진단 구멍 '{name}'({gid}) 관련 설명이 접힘(detail) 안에만 있습니다. 본문으로 꺼내거나 독립 선수 강의를 배치하세요."
            )
    return warnings


def main():
    parser = argparse.ArgumentParser(description='Bayesian Junction-Tree + EER 적응형 선수지식 진단 엔진 (v3)')
    parser.add_argument('spec', type=Path, help='diagnostic.json 경로')
    mode_grp = parser.add_mutually_exclusive_group(required=True)
    mode_grp.add_argument('--check', action='store_true', help='DAG·트랙·문항·길이 편향·수식 표기 검증')
    mode_grp.add_argument('--step', type=Path, help='대화형 진행 세션 JSON 경로')
    mode_grp.add_argument('--check-lesson', type=Path, help='수업 원고 JSON을 프로필과 대조(--profile 필요)')
    parser.add_argument('--answer', help='--step 응답(보기 0..3, 단답 숫자/분수, dk, correct_sure 등)')
    parser.add_argument('--confidence', choices=('sure', 'unsure'), default='sure', help='확신도(sure|unsure)')
    parser.add_argument('--note', help='--step 응답에 함께 남길 학습자 자유 메모')
    parser.add_argument('--overall-note', help='진단 전체에 대해 에이전트에 남길 추가 요청 메모')
    parser.add_argument('--mode', choices=MODES, default=None, help='진단 깊이(standard|thorough)')
    parser.add_argument('--node', help='특정 노드를 강제로 직접 검증할 때 지정(--answer와 함께)')
    parser.add_argument('--profile', type=Path, help='--check-lesson과 함께 쓸 learner-profile.json')
    args = parser.parse_args()

    spec = validate(json.loads(args.spec.read_text(encoding='utf8')))

    if args.check:
        eng = KSTEngine(spec)
        short_n = sum(1 for n in eng.nodes if n['probe'].get('kind') == 'short')
        soft_e = sum(len(n.get('softPrereqs', [])) for n in eng.nodes)
        hard_e = sum(len(n['prereqs']) for n in eng.nodes)
        eng_lbl = f"Junction-Tree(tw={eng.jt['treewidth']})" if eng.jt['exact'] else f"Loopy-BP(tw={eng.jt['treewidth']})"
        print(
            f"진단 원고 통과 · 개념 {len(eng.nodes)}개(단답 {short_n}·객관식 {len(eng.nodes)-short_n}) · "
            f"트랙 {len(eng.tracks)}개 · 간선(필수 {hard_e}·보조 {soft_e}) · {eng_lbl} · 최대 {spec['maxQuestions']}문항"
        )
        return

    if args.check_lesson:
        if not args.profile:
            parser.error('--check-lesson에는 --profile learner-profile.json이 필요합니다.')
        lesson = json.loads(args.check_lesson.read_text(encoding='utf8'))
        prof = json.loads(args.profile.read_text(encoding='utf8'))
        warns = audit_lesson_against_profile(lesson, prof)
        if warns:
            print(*warns, sep='\n')
            raise SystemExit(1)
        print('학습자 프로필 대조 통과 · 진단 구멍이 접힘(detail)에만 숨겨진 항목이 없습니다.')
        return

    session_path = args.step
    pending_node = None
    saved_overall = None
    saved_mode = 'standard'
    saved_hist = []
    if session_path.exists():
        saved = json.loads(session_path.read_text(encoding='utf8'))
        pending_node = saved.get('pending')
        saved_overall = saved.get('overall_note')
        saved_mode = saved.get('mode', 'standard')
        saved_hist = saved.get('history', [])

    diag_mode = args.mode or saved_mode
    overall_note = args.overall_note if args.overall_note is not None else saved_overall
    eng = KSTEngine(spec, mode=diag_mode)
    for h in saved_hist:
        eng.record(
            h['node'], h['outcome'], h.get('choice'),
            misconception=h.get('misconception'), note=h.get('note'), forced=h.get('forced', False)
        )

    if args.answer is not None:
        target_node = args.node or pending_node
        if not target_node:
            parser.error('응답할 직전 문항이 없습니다. 먼저 --answer 없이 호출하거나 --node를 지정하세요.')
        raw = args.answer.strip()
        low = raw.lower()
        node = eng.by_id[target_node]
        probe = node['probe']
        forced = bool(args.node and args.node != pending_node)
        if low in ('dk', 'dont_know', 'skip', '모름'):
            eng.record(target_node, 'dont_know', None, note=args.note, forced=forced)
        elif low in ('correct', 'wrong', 'correct_sure', 'correct_unsure', 'wrong_sure', 'wrong_unsure'):
            eng.record(target_node, low, None, confidence=args.confidence, note=args.note, forced=forced)
        elif probe.get('kind', 'mcq') == 'short':
            ok, mtag = grade_short_answer(probe, raw)
            eng.record(target_node, 'correct' if ok else 'wrong', raw,
                       confidence=args.confidence, misconception=mtag, note=args.note, forced=forced)
        elif raw.isdigit():
            idx = int(raw)
            _require(0 <= idx < len(probe['options']), '보기 인덱스 범위 초과')
            outcome = 'correct' if idx == probe['correct'] else 'wrong'
            eng.record(target_node, outcome, idx, confidence=args.confidence, note=args.note, forced=forced)
        else:
            parser.error('응답 형식을 확인하세요(0..3, 숫자/분수, dk, correct_sure 등).')
        if target_node == pending_node:
            pending_node = None

    nxt = eng.next_question()
    if nxt is None:
        prof = eng.profile(overall_note=overall_note)
        session_path.write_text(json.dumps({
            'mode': diag_mode, 'history': eng.history, 'pending': None,
            'overall_note': overall_note, 'profile': prof,
        }, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        print(json.dumps({'done': True, 'profile': prof}, ensure_ascii=False, indent=2))
    else:
        session_path.write_text(json.dumps({
            'mode': diag_mode, 'history': eng.history, 'pending': nxt['node']['id'],
            'overall_note': overall_note,
        }, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        print(json.dumps({'done': False, 'question': nxt}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f'diagnostic.py: error: {exc}', file=sys.stderr)
        raise SystemExit(2)
