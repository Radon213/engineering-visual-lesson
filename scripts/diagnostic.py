#!/usr/bin/env python3
"""Adaptive prerequisite diagnostic engine based on Knowledge Space Theory (KST).

Zero external dependencies (Python 3.9+ stdlib only). Supports:
- Prerequisite DAG validation (acyclic, layer monotonicity, exposed-math checks)
- Component-factored exact KST down-set enumeration with BLIM 3-outcome updating
  (correct / wrong / dont_know)
- Half-Split information gain + immediate downward-drill question selection
- Turn-by-turn CLI (--step) for chat-based interviews and JSON profile export
"""
import argparse
from collections import defaultdict, deque
import json
import math
from pathlib import Path
import re
import sys

LAYERS = ('math_base', 'foundation', 'midterm', 'target')
LAYER_RANK = {name: i for i, name in enumerate(LAYERS)}
LAYER_KO = {
    'math_base': '기초 수학·물리',
    'foundation': '핵심 선수지식',
    'midterm': '직전 단원·중간 범위',
    'target': '목표 시험 범위',
}

DEFAULT_PARAMS = {
    'beta': 0.07,       # careless slip when truly mastered
    'eta': 0.10,        # lucky guess when not mastered (with "I don't know" button)
    'beta_dk': 0.02,    # pressing "I don't know" when truly mastered
    'mastered_th': 0.80,
    'gap_th': 0.25,
    'min_info': 0.35,
}

RAW_MATH = re.compile(
    r'(?<![A-Za-z0-9_\\])(?:'
    r'[A-Za-zΑ-Ωα-ω∂δΔ]_(?:\{[^{}]+\}|[A-Za-z0-9]{1,3})'
    r'|[A-Za-zΑ-Ωα-ω∂δΔ]\^(?:\{[^{}]+\}|\*|[0-9T])'
    r')(?![A-Za-z0-9_])'
)
CODE_HINT = re.compile(r'코드|파일명|변수명|식별자|명령어|JSON|HTML|CSS|Python')


def _require(cond, msg):
    if not cond:
        raise ValueError(msg)


def _check_clean_text(where, text):
    _require(isinstance(text, str) and text.strip(), f'{where} · 비어 있지 않은 문자열이 필요합니다.')
    plain = re.sub(r'\$[^$]*\$', ' ', text)
    if CODE_HINT.search(plain):
        return
    if re.search(r'[가-힣δΔ∂≤≥±]', plain):
        m = RAW_MATH.search(plain)
        if m:
            raise ValueError(f'{where} · {m.group(0)} 그대로 노출 · $...$ 안에서 조판하거나 한국어로 쓰세요.')
    brace = re.search(r'[A-Za-z][_^]\{[^}]+\}', plain)
    if brace:
        raise ValueError(f'{where} · {brace.group(0)} 그대로 노출 · $...$ 안에서 조판하세요.')


def topo_order(nodes):
    """Return topological ordering (prerequisites before dependents); raise on cycle."""
    by_id = {n['id']: n for n in nodes}
    indeg = {n['id']: len(n['prereqs']) for n in nodes}
    children = defaultdict(list)
    for n in nodes:
        for p in n['prereqs']:
            children[p].append(n['id'])
    q = deque(n['id'] for n in nodes if indeg[n['id']] == 0)
    order = []
    while q:
        u = q.popleft()
        order.append(u)
        for v in children[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    _require(len(order) == len(nodes), '선수 지식 그래프에 순환(cycle)이 있습니다.')
    return order


def validate(data):
    """Validate diagnostic.json schema, DAG acyclicity, layer ordering, and micro-probes."""
    _require(isinstance(data, dict), '진단 원고는 JSON 객체여야 합니다.')
    _require(data.get('diagnostic') == 1, 'diagnostic 버전을 1로 지정하세요.')
    for k in ('course', 'title', 'intro'):
        _check_clean_text(k, data.get(k))
    nodes = data.get('nodes')
    _require(isinstance(nodes, list) and 3 <= len(nodes) <= 40, 'nodes는 3~40개 개념으로 구성하세요.')

    by_id = {}
    for idx, n in enumerate(nodes, 1):
        _require(isinstance(n, dict), f'nodes[{idx}]는 객체여야 합니다.')
        nid = n.get('id')
        _require(isinstance(nid, str) and re.fullmatch(r'[a-z][a-z0-9-]*', nid),
                 f'nodes[{idx}].id는 소문자·숫자·하이픈 형식이어야 합니다.')
        _require(nid not in by_id, f'중복 개념 ID: {nid}')
        _check_clean_text(f'{nid}.name', n.get('name'))
        layer = n.get('layer')
        _require(layer in LAYER_RANK, f'{nid}.layer는 {LAYERS} 중 하나여야 합니다.')
        prereqs = n.get('prereqs')
        _require(isinstance(prereqs, list) and len(prereqs) == len(set(prereqs)),
                 f'{nid}.prereqs는 중복 없는 리스트여야 합니다.')
        probe = n.get('probe')
        _require(isinstance(probe, dict), f'{nid}.probe가 필요합니다.')
        _check_clean_text(f'{nid}.probe.prompt', probe.get('prompt'))
        opts = probe.get('options')
        _require(isinstance(opts, list) and 2 <= len(opts) <= 4,
                 f'{nid}.probe.options는 2~4개 보기여야 합니다.')
        for oi, opt in enumerate(opts, 1):
            _check_clean_text(f'{nid}.probe.options[{oi}]', opt)
        _require(len(set(o.strip() for o in opts)) == len(opts), f'{nid}.probe.options에 중복 보기가 있습니다.')
        corr = probe.get('correct')
        _require(type(corr) is int and 0 <= corr < len(opts), f'{nid}.probe.correct 범위 오류')
        _check_clean_text(f'{nid}.probe.explain', probe.get('explain'))
        misc = probe.get('misconceptions')
        if misc is not None:
            _require(isinstance(misc, list) and len(misc) == len(opts),
                     f'{nid}.probe.misconceptions 길이는 options와 같아야 합니다.')
            _require(misc[corr] is None, f'{nid}.probe.misconceptions[correct]는 null이어야 합니다.')
            for mi, tag in enumerate(misc):
                if mi != corr and tag is not None:
                    _require(isinstance(tag, str) and tag.strip(), f'{nid}.probe.misconceptions[{mi}] 문자열 오류')
        by_id[nid] = n

    for n in nodes:
        nid = n['id']
        for p in n['prereqs']:
            _require(p in by_id, f'{nid}.prereqs에 없는 노드 {p}가 있습니다.')
            _require(p != nid, f'{nid}는 자기 자신을 선수 노드로 둘 수 없습니다.')
            _require(LAYER_RANK[by_id[p]['layer']] <= LAYER_RANK[n['layer']],
                     f'{nid}({n["layer"]})의 선수 노드 {p}({by_id[p]["layer"]})가 더 높은 계층에 있습니다.')

    topo_order(nodes)
    _require(any(n['layer'] == 'target' for n in nodes), '최소 1개 이상의 target 계층 노드가 필요합니다.')
    max_q = data.get('maxQuestions', min(12, len(nodes)))
    _require(type(max_q) is int and 3 <= max_q <= len(nodes),
             f'maxQuestions는 3~{len(nodes)} 정수여야 합니다.')
    out = dict(data)
    out['maxQuestions'] = max_q
    return out


def _weak_components(nodes):
    """Split DAG into weakly connected components for exact factored KST inference."""
    adj = defaultdict(set)
    for n in nodes:
        u = n['id']
        adj[u]
        for p in n['prereqs']:
            adj[u].add(p)
            adj[p].add(u)
    seen = set()
    comps = []
    for n in nodes:
        start = n['id']
        if start in seen:
            continue
        comp = []
        q = deque([start])
        seen.add(start)
        while q:
            u = q.popleft()
            comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    q.append(v)
        comps.append(comp)
    return comps


def _enumerate_downsets(comp_ids, prereq_map, limit=4096):
    """Enumerate all valid KST knowledge states (down-sets) in a component.

    A subset K is a valid down-set iff for every u in K, prereqs(u) <= K.
    Returns (list_of_bitmasks, exact_bool). If state count exceeds limit,
    returns (None, False) so caller falls back to DAG belief propagation.
    """
    idx = {nid: i for i, nid in enumerate(comp_ids)}
    k = len(comp_ids)
    # Process in topological order inside component
    sub_nodes = [{'id': u, 'prereqs': [p for p in prereq_map[u] if p in idx]} for u in comp_ids]
    order = topo_order(sub_nodes)
    pmask = [0] * k
    for u in order:
        m = 0
        for p in prereq_map[u]:
            if p in idx:
                m |= (1 << idx[p])
        pmask[idx[u]] = m

    states = [0]
    for u in order:
        bit = 1 << idx[u]
        need = pmask[idx[u]]
        added = [s | bit for s in states if (s & need) == need]
        states.extend(added)
        if len(states) > limit:
            return None, False
    return states, True


class KSTEngine:
    """Factored KST + BLIM multiplicative updating + downward-drill selector."""

    def __init__(self, spec, params=None):
        self.spec = validate(spec)
        self.params = dict(DEFAULT_PARAMS, **(params or {}))
        self.nodes = self.spec['nodes']
        self.by_id = {n['id']: n for n in self.nodes}
        self.order = topo_order(self.nodes)
        self.prereq_map = {n['id']: list(n['prereqs']) for n in self.nodes}
        self.children_map = defaultdict(list)
        for n in self.nodes:
            for p in n['prereqs']:
                self.children_map[p].append(n['id'])

        # Precompute transitive ancestors and descendants for fallback / frontier
        self.ancestors = {}
        self.descendants = {}
        for u in self.order:
            anc = set(self.prereq_map[u])
            for p in self.prereq_map[u]:
                anc |= self.ancestors[p]
            self.ancestors[u] = anc
        for u in reversed(self.order):
            desc = set(self.children_map[u])
            for c in self.children_map[u]:
                desc |= self.descendants[c]
            self.descendants[u] = desc

        # Build exact KST state space per weakly connected component
        self.components = []
        self.node_comp = {}
        for ci, comp_ids in enumerate(_weak_components(self.nodes)):
            ordered = [u for u in self.order if u in set(comp_ids)]
            states, exact = _enumerate_downsets(ordered, self.prereq_map)
            comp = {
                'ids': ordered,
                'idx': {u: i for i, u in enumerate(ordered)},
                'states': states,
                'exact': exact,
            }
            self.components.append(comp)
            for u in ordered:
                self.node_comp[u] = ci

        self.reset()

    def reset(self):
        self.history = []  # list of {'node': id, 'outcome': 'correct'|'wrong'|'dont_know', 'choice': int|None, 'misconception': str|None}
        self.weights = []
        self.fallback_p = {}
        for comp in self.components:
            if comp['exact']:
                n = len(comp['states'])
                self.weights.append([1.0 / n] * n)
            else:
                self.weights.append(None)
                for u in comp['ids']:
                    self.fallback_p[u] = 0.5

    def _likelihood_factors(self, outcome):
        p = self.params
        if outcome == 'correct':
            return 1.0 - p['beta'], p['eta']
        if outcome == 'wrong':
            return p['beta'], 1.0 - p['eta']
        if outcome == 'dont_know':
            return p['beta_dk'], 1.0
        raise ValueError(f'알 수 없는 응답 유형: {outcome}')

    def record(self, node_id, outcome, choice=None):
        """Apply BLIM multiplicative update for one observed response."""
        _require(node_id in self.by_id, f'알 수 없는 노드: {node_id}')
        l_in, l_out = self._likelihood_factors(outcome)
        ci = self.node_comp[node_id]
        comp = self.components[ci]

        if comp['exact']:
            bit = 1 << comp['idx'][node_id]
            w = self.weights[ci]
            states = comp['states']
            total = 0.0
            for i, s in enumerate(states):
                w[i] *= l_in if (s & bit) else l_out
                total += w[i]
            if total > 0:
                inv = 1.0 / total
                for i in range(len(w)):
                    w[i] *= inv
        else:
            # Fallback monotonic DAG Bayesian update
            def bayes(prior, a, b):
                num = prior * a
                den = num + (1.0 - prior) * b
                return num / den if den > 0 else prior
            self.fallback_p[node_id] = bayes(self.fallback_p[node_id], l_in, l_out)
            if outcome == 'correct':
                for a in self.ancestors[node_id]:
                    self.fallback_p[a] = max(self.fallback_p[a], bayes(self.fallback_p[a], 0.88, 0.25))
            else:
                for d in self.descendants[node_id]:
                    self.fallback_p[d] = min(self.fallback_p[d], bayes(self.fallback_p[d], 0.08 if outcome == 'wrong' else 0.02, 0.95))

        misc_tag = None
        if outcome == 'wrong' and choice is not None:
            miscs = self.by_id[node_id]['probe'].get('misconceptions')
            if miscs and 0 <= choice < len(miscs):
                misc_tag = miscs[choice]

        self.history.append({
            'node': node_id,
            'outcome': outcome,
            'choice': choice,
            'misconception': misc_tag,
        })

    def marginals(self):
        """Return P(node is mastered) for every node in topological order."""
        out = {}
        for ci, comp in enumerate(self.components):
            if comp['exact']:
                w = self.weights[ci]
                states = comp['states']
                for u, idx in comp['idx'].items():
                    bit = 1 << idx
                    out[u] = sum(w[i] for i, s in enumerate(states) if s & bit)
            else:
                for u in comp['ids']:
                    out[u] = self.fallback_p[u]
        return out

    def classify(self, probs=None):
        probs = probs or self.marginals()
        m_th = self.params['mastered_th']
        g_th = self.params['gap_th']
        status = {}
        for u in self.order:
            p = probs[u]
            if p >= m_th:
                status[u] = 'mastered'
            elif p <= g_th:
                status[u] = 'gap'
            else:
                status[u] = 'shaky'
        return status

    def is_done(self):
        if len(self.history) >= self.spec['maxQuestions']:
            return True
        asked = {h['node'] for h in self.history}
        probs = self.marginals()
        unasked = [u for u in self.order if u not in asked]
        if not unasked:
            return True
        # Stop if every node is decisively classified
        status = self.classify(probs)
        if all(s != 'shaky' for s in status.values()):
            return True
        # Or if no unasked question carries meaningful half-split information
        best_info = max(1.0 - abs(2.0 * probs[u] - 1.0) for u in unasked)
        return best_info < self.params['min_info']

    def next_question(self):
        """Select next node via Half-Split + immediate downward drill on miss."""
        if self.is_done():
            return None
        asked = {h['node'] for h in self.history}
        probs = self.marginals()
        unasked = [u for u in self.order if u not in asked]
        if not unasked:
            return None

        direct_drill = set()
        deep_drill = set()
        drill_from = None
        if self.history and self.history[-1]['outcome'] in ('wrong', 'dont_know'):
            prev = self.history[-1]['node']
            drill_from = prev
            direct_drill = {p for p in self.prereq_map[prev] if p not in asked and probs[p] > 0.12 and probs[p] < 0.88}
            if not direct_drill:
                deep_drill = {a for a in self.ancestors[prev] if a not in asked and probs[a] > 0.12 and probs[a] < 0.88}

        def score(u):
            info = 1.0 - abs(2.0 * probs[u] - 1.0)
            bonus = 0.0
            if u in direct_drill:
                # Immediately drop one prerequisite tier ("어 이걸 몰라? 그럼 그 바로 아래인 이건?")
                bonus += 2.0 + 0.1 * LAYER_RANK[self.by_id[u]['layer']]
            elif u in deep_drill:
                bonus += 1.0 + 0.1 * LAYER_RANK[self.by_id[u]['layer']]
            elif not self.history:
                # First question prefers midterm/target gateway with high split value
                r = LAYER_RANK[self.by_id[u]['layer']]
                bonus += 0.25 if r == 2 else (0.15 if r == 3 else 0.0)
            # Mild tie-breaker: prefer nodes with more dependents (higher leverage)
            leverage = 0.01 * len(self.descendants[u])
            return (bonus + info + leverage, -self.order.index(u))

        best = max(unasked, key=score)
        reason = 'drill' if best in direct_drill or best in deep_drill else ('start' if not self.history else 'split')
        return {
            'node': self.by_id[best],
            'p': round(probs[best], 4),
            'reason': reason,
            'drillFrom': drill_from if reason == 'drill' else None,
            'step': len(self.history) + 1,
            'maxQuestions': self.spec['maxQuestions'],
        }

    def profile(self):
        """Build final learner-profile.json ready for curriculum & lesson generation."""
        probs = self.marginals()
        status = self.classify(probs)
        frontier = [
            u for u in self.order
            if status[u] != 'mastered' and all(status[p] == 'mastered' for p in self.prereq_map[u])
        ]
        misconceptions = []
        for h in self.history:
            if h['misconception'] and h['misconception'] not in misconceptions:
                misconceptions.append(h['misconception'])

        nodes_out = {}
        for u in self.order:
            n = self.by_id[u]
            nodes_out[u] = {
                'name': n['name'],
                'layer': n['layer'],
                'p': round(probs[u], 4),
                'status': status[u],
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
            {'id': u, 'name': self.by_id[u]['name'], 'status': status[u]}
            for u in self.order if self.by_id[u]['layer'] == 'target'
        ]

        return {
            'version': 1,
            'course': self.spec['course'],
            'answered': len(self.history),
            'totalNodes': len(self.nodes),
            'nodes': nodes_out,
            'frontier': frontier,
            'misconceptions': misconceptions,
            'recommendations': {
                'standalone_prereq_lessons': standalone_prereqs,
                'inline_refreshers': inline_refreshers,
                'skip_as_mastered': skip_mastered,
                'target_lessons': target_plan,
            },
            'history': list(self.history),
        }


def replay(spec, answers):
    """Deterministic replay of a sequence of (node_id, outcome[, choice]) tuples."""
    eng = KSTEngine(spec)
    for item in answers:
        if len(item) == 2:
            eng.record(item[0], item[1])
        else:
            eng.record(item[0], item[1], item[2])
    return eng


def audit_lesson_against_profile(lesson_data, profile):
    """Advisory check linking learner-profile.json gaps to a lesson's main prose."""
    warnings = []
    gap_ids = profile.get('recommendations', {}).get('standalone_prereq_lessons', [])
    nodes = profile.get('nodes', {})
    # Collect main (non-detail) text vs detail-only text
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
        # Check if core 2+ char Korean keywords from gap name appear ONLY in detail
        tokens = [w for w in re.findall(r'[가-힣]{2,}', name) if w not in ('기초', '개념', '이해', '방법')]
        if tokens and not any(t in main_text for t in tokens) and any(t in detail_text for t in tokens):
            warnings.append(
                f"진단 구멍 '{name}'({gid}) 관련 설명이 접힘(detail) 안에만 있습니다. 본문으로 꺼내거나 독립 선수 강의를 배치하세요."
            )
    return warnings


def main():
    parser = argparse.ArgumentParser(description='KST 적응형 선수지식 진단 엔진')
    parser.add_argument('spec', type=Path, help='diagnostic.json 경로')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true', help='DAG·문항·수식 표기 검증')
    mode.add_argument('--step', type=Path, help='대화형 진행 세션 JSON 경로')
    mode.add_argument('--check-lesson', type=Path, help='수업 원고 JSON을 프로필과 대조(--profile 필요)')
    parser.add_argument('--answer', help='--step에서 직전 문항의 응답(보기 인덱스 0..3 또는 dk/correct/wrong)')
    parser.add_argument('--profile', type=Path, help='--check-lesson과 함께 쓸 learner-profile.json')
    args = parser.parse_args()

    spec = json.loads(args.spec.read_text(encoding='utf8'))
    spec = validate(spec)
    eng = KSTEngine(spec)

    if args.check:
        comp_sizes = [len(c['states']) if c['exact'] else -1 for c in eng.components]
        print(f"진단 원고 통과 · 개념 {len(eng.nodes)}개 · 컴포넌트 {len(eng.components)}개(상태수 {comp_sizes}) · 최대 {spec['maxQuestions']}문항")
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

    # Turn-by-turn --step session for chat-native interviews
    session_path = args.step
    history = []
    pending_node = None
    if session_path.exists():
        saved = json.loads(session_path.read_text(encoding='utf8'))
        history = saved.get('history', [])
        pending_node = saved.get('pending')
        for h in history:
            eng.record(h['node'], h['outcome'], h.get('choice'))

    if args.answer is not None:
        if not pending_node:
            parser.error('응답할 직전 문항이 없습니다. 먼저 --answer 없이 호출하세요.')
        raw = args.answer.strip().lower()
        node = eng.by_id[pending_node]
        if raw in ('dk', 'dont_know', 'skip', '모름'):
            eng.record(pending_node, 'dont_know', None)
        elif raw in ('correct', 'wrong'):
            eng.record(pending_node, raw, None)
        elif raw.isdigit():
            idx = int(raw)
            _require(0 <= idx < len(node['probe']['options']), '보기 인덱스 범위 초과')
            outcome = 'correct' if idx == node['probe']['correct'] else 'wrong'
            eng.record(pending_node, outcome, idx)
        else:
            parser.error('응답은 0..3, dk, correct, wrong 중 하나여야 합니다.')
        pending_node = None

    nxt = eng.next_question()
    if nxt is None:
        prof = eng.profile()
        session_path.write_text(json.dumps({'history': eng.history, 'pending': None, 'profile': prof},
                                           ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        print(json.dumps({'done': True, 'profile': prof}, ensure_ascii=False, indent=2))
    else:
        session_path.write_text(json.dumps({'history': eng.history, 'pending': nxt['node']['id']},
                                           ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        print(json.dumps({'done': False, 'question': nxt}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f'diagnostic.py: error: {exc}', file=sys.stderr)
        raise SystemExit(2)
