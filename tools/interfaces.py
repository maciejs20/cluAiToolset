"""interfaces: the device interfaces of a project's controllers and objects, read from its system-gm.json.

Object Manager writes system-gm.json with every save of a project: per controller its built-in features, methods,
events, user features and objects, and per object (module IO and virtual objects) the features, methods and events
of the exact interface of that module type and firmware, each with its index (confirmed in snapshot).
The file also holds the project key: this module returns only interface data and never the key.
Library use: load(project_dir) -> list of controller dicts, or None when the file has no controller list.
"""
import json
import os

KINDS = ('get', 'set', 'execute', 'add_event')


def _entries(items, call_type=None):
    """{index: name} of features, methods or events; call_type 'SET' or 'EXECUTE' filters methods."""
    out = {}
    for it in items or []:
        if call_type is not None and it.get('callType') != call_type:
            continue
        if isinstance(it.get('index'), int):
            out.setdefault(it['index'], it.get('name', '?'))
    return out


def _index_map(obj):
    """{kind: {index: name}} for one controller or object: get = every feature, set = writable features (access
    ALL or WRITE) and SET methods, execute = EXECUTE methods, add_event = events."""
    feats = obj.get('embeddedFeatures') or []
    writable = [f for f in feats if f.get('accessType') in ('ALL', 'WRITE')]
    setters = _entries(writable)
    for idx, name in _entries(obj.get('methods'), 'SET').items():
        setters.setdefault(idx, name)
    return {'get': _entries(feats), 'set': setters, 'execute': _entries(obj.get('methods'), 'EXECUTE'),
            'add_event': _entries(obj.get('events'))}


def _object(o):
    """Interface dict of one module IO or virtual object."""
    return {'name': o.get('name', ''), 'tech': o.get('nameOnCLU', ''), 'type': o.get('type') or o.get('typeName', '?'),
            'indexes': _index_map(o)}


def load(project_dir):
    """Controllers of the project: list of {'name', 'tech', 'hw_type', 'fw', 'builtin_features', 'methods',
    'user_features', 'indexes', 'objects'}; None when system-gm.json is missing or has no 'clus' list.
    Raises ValueError when the file is not JSON."""
    path = os.path.join(project_dir, 'system-gm.json')
    if not os.path.isfile(path):
        return None
    with open(path, encoding='utf-8-sig') as f:
        data = json.load(f)
    clus = data.get('clus') if isinstance(data, dict) else None
    if not isinstance(clus, list):
        return None
    out = []
    for c in clus:
        objects = [_object(o) for o in (c.get('modules') or []) + (c.get('peripheries') or [])]
        out.append({'name': c.get('name', ''), 'tech': c.get('nameOnCLU', ''), 'hw_type': c.get('hardwareType', ''),
                    'fw': c.get('firmwareVersion', ''),
                    'builtin_features': [f.get('name', '') for f in c.get('embeddedFeatures') or []],
                    'methods': [m.get('name', '') for m in c.get('methods') or []],
                    'user_features': [f.get('name', '') for f in c.get('definedFeatures') or []],
                    'indexes': _index_map(c), 'objects': objects})
    return out


def controller(ctrls, name, tech=None):
    """The controller dict with technical name tech when given and present (a controller renamed after OM last wrote
    system-gm.json keeps its technical name; a stale entry may carry the new name), else the one named name, or None
    (also when ctrls is None)."""
    for c in ctrls or []:
        if tech and c['tech'] == tech:
            return c
    for c in ctrls or []:
        if c['name'] == name:
            return c
    return None
