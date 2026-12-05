"""Conservative, read-only suggestions from the existing organization inventory."""
import os
import re

DOCUMENT_TYPES = {'.pdf', '.docx', '.xlsx', '.pptx', '.txt', '.md', '.csv', '.odt', '.ods'}
CODE = re.compile(r'^(\d{2}|\d{4})(?=[\s_.-]|$)')
MAX_PROPOSALS = 30


def path_key(path):
    return os.path.normpath(os.path.abspath(os.path.expanduser(path))).casefold()


def protected(path, rules):
    candidate = path_key(path)
    for raw in rules.get('protected_paths', []):
        if not os.path.isabs(os.path.expanduser(raw)):
            # Relative protection rules have an ambiguous base. Fail closed.
            return True
        key = path_key(raw)
        if candidate == key or candidate.startswith(key.rstrip(os.sep) + os.sep):
            return True
    return False


def prefix(entry):
    match = CODE.match(entry.get('name', ''))
    return match.group(1) if match else ''


def complete(root):
    return root.get('status') == 'ok' and not root.get('truncated')


def plan_organization(data):
    """Return proposals, never actions; no file content or filesystem access."""
    roots = {r['label']: r for r in data.get('inventory', [])
             if r.get('label') in ('Desktop', 'Downloads', 'Documents')}
    memory = data.get('memory', {})
    rules = memory.get('rules', {}) if memory.get('status') == 'loaded' else {}
    limit = rules.get('desktop_limit', 10)
    labels = {c['code']: c['label'] for c in rules.get('categories', [])}
    docs = roots.get('Documents', {})
    desktop = roots.get('Desktop', {})
    destinations = {}
    if complete(docs):
        for item in docs.get('entries', []):
            code = prefix(item)
            if code and item.get('kind') in ('folder', 'link'):
                destinations.setdefault(code, []).append(item)

    suggestions = []
    claimed = set()
    for label in ('Desktop', 'Downloads'):
        root = roots.get(label, {})
        if not complete(root) or memory.get('status') == 'invalid_or_unreadable':
            continue
        for item in root.get('entries', []):
            code = prefix(item)
            matches = destinations.get(code, [])
            if (item.get('kind') != 'file' or item.get('extension') not in DOCUMENT_TYPES
                    or not code or len(matches) != 1 or matches[0].get('kind') != 'folder'):
                continue
            folder = matches[0]
            source = item['path']
            target = os.path.join(folder['path'], item['name'])
            key = path_key(target)
            if (protected(source, rules) or protected(target, rules)
                    or key in claimed or path_key(source) == key):
                continue
            claimed.add(key)
            suggestions.append({
                'source': source, 'target': target,
                'category': f'{code} {labels[code]}' if code in labels else folder['name'],
                'reason': '文件名编号与 Documents 中唯一现有目录匹配；仅为元数据线索，须确认内容及用途。',
                'risk': '中 — 未扫描目标目录内部；确认同名冲突、同步、引用、备份和权限后再决定。',
                'priority': 'P1' if label == 'Desktop' else 'P2',
            })
            if len(suggestions) >= MAX_PROPOSALS:
                break
        if len(suggestions) >= MAX_PROPOSALS:
            break

    if complete(desktop):
        count = desktop.get('observed_count', len(desktop.get('entries', [])))
        current = f'已观察 {count} 个可见条目；建议入口目标 {limit} 个。'
        actions = ['保留现有项目目录；优先使用快捷入口而非移动项目。']
        if count > limit:
            actions.append(f'当前超过建议目标 {count - limit} 项；逐项审查，先整理已明确编号的文档。')
    else:
        current = '桌面未完整扫描；数量和整理优先级待核实。'
        actions = ['核实实际桌面位置、权限和扫描覆盖范围，不把未扫描当成空目录。']
    if not complete(docs):
        actions.append('Documents 未完整扫描，暂不推断分类目标路径。')
    if memory.get('status') == 'invalid_or_unreadable':
        actions.append('本地规则不可读，暂停具体路径建议，先核实保护规则。')
    if not suggestions:
        actions.append('没有足够证据给出具体移动路径；未编号、歧义、受保护和非文档项目留待人工核实。')
    target = ['保留已确认的高频入口']
    if limit > 1:
        target.append('待整理入口（名称和位置待确认）')
    if labels and limit > 2:
        target += [f'{code} {labels[code]}（按需使用快捷入口）' for code in sorted(labels)[:limit - 2]]
    return {'recommendations': suggestions,
            'desktop': {'current': current, 'target': target, 'actions': actions},
            'memory_updates': []}
