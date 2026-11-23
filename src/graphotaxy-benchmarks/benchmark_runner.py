#!/usr/bin/env python3
"""Sequential, logged graphotaxy benchmark campaigns. Python 3.9+."""
import argparse
import csv
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import random
import re
import shlex
import shutil
import statistics
import subprocess
import sys
from datetime import datetime, timezone

VARIANTS = {
    'full': [],
    'no_smart_order': ['--disable-smart-order'],
    'no_class_propagations': ['--disable-class-propagations'],
    'no_fisc_propagations': ['--disable-fisc-propagations'],
    'no_recognizer_caches': ['--disable-recognizer-caches'],
}
METRICS = ['total_wall', 'wall_per_graph', 'total_user', 'total_sys',
           'max_rss_mib', 'decided_min_pct', 'decided_max_pct']
FIELDS = ['suite', 'name', 'variant', 'repeat', 'run_id', 'status', 'error',
          'input', 'sha256', 'exponential', 'p', 'graphs', 'n', 'm_avg',
          'density_avg', 'reported_n', 'reported_m', 'total_wall', 'total_user',
          'total_sys', 'wall_per_graph', 'user_per_graph', 'sys_per_graph',
          'max_rss_kib', 'max_rss_mib', 'total_classes', 'unknown_min',
          'unknown_max', 'decided_min', 'decided_max', 'decided_min_pct',
          'decided_max_pct', 'recognizers_called', 'recognizers_total',
          'cache_hits', 'cache_misses', 'skipped_inclusions', 'skipped_exclusions',
          'skipped_fiscs', 'glasgow_clique_runs', 'glasgow_subgraph_runs']


def utc():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def capture(command, cwd=None):
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
        return {'returncode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
    except OSError as exc:
        return {'error': str(exc)}


def git_info(path):
    info = {'path': str(path)}
    for label, command in {
        'root': ['rev-parse', '--show-toplevel'],
        'commit': ['rev-parse', 'HEAD'],
        'status': ['status', '--porcelain=v1'],
        'diff': ['diff', '--binary', 'HEAD'],
    }.items():
        info[label] = capture(['git', '-C', str(path), *command])
    return info


def snapshot_paths(paths, destination):
    records = []
    for index, source in enumerate(paths, 1):
        target = destination / f'{index:02d}-{source.name}'
        files = sorted(p for p in source.rglob('*') if p.is_file()) if source.is_dir() else [source]
        for file in files:
            relative = file.relative_to(source) if source.is_dir() else Path(file.name)
            saved = target / relative if source.is_dir() else target
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file, saved)
            records.append({'source': str(file), 'saved': str(saved.relative_to(destination.parent)),
                            'sha256': sha256(saved)})
    return records


def graph6_stats(path):
    # Scan one graph at a time, outside the measured process. NetworkX is already
    # a graphotaxy dependency. Do not keep the connected-graph collection in RAM.
    import networkx as nx
    count = edges = 0
    order = None
    with path.open('rb') as source:
        for line in source:
            line = line.strip()
            for header in (b'>>graph6<<', b'>>sparse6<<'):
                if line.startswith(header):
                    line = line[len(header):]
            if not line:
                continue
            graph = nx.from_sparse6_bytes(line) if line.startswith(b':') else nx.from_graph6_bytes(line)
            n = len(graph)
            if order is not None and n != order:
                raise ValueError(f'Mixed graph orders in {path}')
            if graph.is_multigraph() or nx.number_of_selfloops(graph):
                raise ValueError(f'Non-simple graph in {path}')
            order = n
            count += 1
            edges += graph.number_of_edges()
    if not count:
        raise ValueError(f'Empty graph file: {path}')
    return {'graphs': count, 'n': order, 'm_avg': edges / count,
            'density_avg': 2 * edges / (count * order * (order - 1)) if order > 1 else 0.0}


def parse_output(text, timing):
    text = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', text).replace('\r', '\n')
    def required(pattern):
        matches = list(re.finditer(pattern, text, re.M))
        if len(matches) != 1:
            raise ValueError(f'Expected exactly one summary match for {pattern!r}; found {len(matches)}')
        return matches[0]
    size = required(r'^Analyzed\s+(\d+)\s+graphs?\s+on\s+(\d+)\s+nodes?\s+and\s+(\d+)\s+edges?')
    classes = required(r'^\s*-\s*classification universe size:\s*(\d+)\s*$')
    unknown = required(r'^We have\s+(?:between\s+(\d+)\s+and\s+(\d+)|(\d+))\s+classes with unknown status\.')
    count, n, m = map(int, size.groups())
    total = int(classes[1])
    lo = int(unknown[1] or unknown[3]); hi = int(unknown[2] or unknown[3])
    if count <= 0 or total <= 0 or not 0 <= lo <= hi <= total:
        raise ValueError('Invalid counts in graphotaxy summary')
    tokens = re.search(r'^BENCH_TIME\t([^\n]+)$', timing, re.M)
    if not tokens:
        raise ValueError('Missing GNU time measurements')
    wall, user, system, rss, code = tokens[1].strip().split('\t')
    wall, user, system = map(float, (wall, user, system))
    if int(code) != 0 or any(not math.isfinite(x) or x < 0 for x in (wall, user, system)):
        raise ValueError('Invalid timing or non-zero exit status')
    result = dict(graphs=count, reported_n=n, reported_m=m, n=n, m_avg=m,
                  total_classes=total, unknown_min=lo, unknown_max=hi,
                  decided_min=total-hi, decided_max=total-lo,
                  decided_min_pct=100*(total-hi)/total, decided_max_pct=100*(total-lo)/total,
                  total_wall=wall, total_user=user, total_sys=system,
                  wall_per_graph=wall/count, user_per_graph=user/count, sys_per_graph=system/count,
                  max_rss_kib=int(rss), max_rss_mib=int(rss)/1024)
    patterns = {
        ('recognizers_called', 'recognizers_total'): r'(\d+)\s+(?:/|out of)\s+(\d+)\s+recognizers were called by the analyzer',
        ('cache_hits', 'cache_misses'): r'(\d+)\s+cache hits and\s+(\d+)\s+cache misses',
        ('skipped_inclusions',): r'(\d+)\s+classes were skipped thanks to inclusion relationships',
        ('skipped_exclusions',): r'(\d+)\s+classes were skipped thanks to exclusion relationships',
        ('skipped_fiscs',): r'(\d+)\s+classes were skipped thanks to acquired knowledge about FISCs',
        ('glasgow_clique_runs',): r'Glasgow Clique Solver was run\s+(\d+)',
        ('glasgow_subgraph_runs',): r'Glasgow Subgraph Solver was run\s+(\d+)',
    }
    for keys, pattern in patterns.items():
        found = re.search(pattern, text)
        if found:
            result.update(zip(keys, map(int, found.groups())))
    return result


def quartiles(values):
    values = sorted(values)
    if len(values) == 1:
        return values[0], values[0], values[0]
    q1, median, q3 = statistics.quantiles(values, n=4, method='inclusive')
    return q1, median, q3


def summarise(rows, output):
    groups = {}
    for row in rows:
        if row['status'] == 'ok':
            groups.setdefault((row['name'], row['variant']), []).append(row)
    records = []
    for (name, variant), group in groups.items():
        record = {'name': name, 'variant': variant, 'repetitions': len(group)}
        for metric in METRICS:
            values = [float(row[metric]) for row in group]
            q1, med, q3 = quartiles(values)
            record.update({f'{metric}_median': med, f'{metric}_q1': q1, f'{metric}_q3': q3,
                           f'{metric}_iqr': q3-q1, f'{metric}_min': min(values), f'{metric}_max': max(values)})
        records.append(record)
    if records:
        with (output/'summary.csv').open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]))
            writer.writeheader(); writer.writerows(records)


def compare_statuses(output, repetitions, names):
    comparisons = []
    for name in names:
        for repeat in range(1, repetitions+1):
            a = output/'runs'/f'{name}--r{repeat:02d}--full'/'statuses'
            b = output/'runs'/f'{name}--r{repeat:02d}--no_smart_order'/'statuses'
            af, bf = sorted(a.glob('*.json')), sorted(b.glob('*.json'))
            record = {'name': name, 'repeat': repeat}
            if len(af) != 1 or len(bf) != 1:
                record['status'] = 'missing_or_multiple_exports'
            else:
                left, right = json.loads(af[0].read_text()), json.loads(bf[0].read_text())
                differences = {k: [left.get(k), right.get(k)] for k in sorted(left.keys()|right.keys())
                               if left.get(k) != right.get(k)}
                record.update(status='different' if differences else 'equal', differences=differences)
            comparisons.append(record)
    write_json(output/'classification-comparisons.json', comparisons)
    return comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite', choices=['ablation', 'real', 'synthetic', 'connected'])
    parser.add_argument('inputs', nargs='+', type=Path, help='Files, or dataset directories')
    parser.add_argument('--main', type=Path, default=Path('main.py'))
    parser.add_argument('--output', type=Path, help='New directory; must not already exist')
    parser.add_argument('--time-bin', type=Path, default=Path('/usr/bin/time'), help='GNU time executable')
    parser.add_argument('--repeats', type=int, help='Default: ablation/real 3; synthetic/connected 1')
    parser.add_argument('--max-n', type=int, default=9, help='Connected suite: maximum order')
    parser.add_argument('--seed', type=int, default=20261001, help='Ablation scheduling seed, NOT graph generation')
    parser.add_argument('--hash-seed', type=int, default=0)
    parser.add_argument('--snapshot', type=Path, action='append', default=[], help='Copy/hash an ISGCI file, config, binary, or directory; repeatable')
    parser.add_argument('--dependency-repo', type=Path, action='append', default=[], help='Record Git state of e.g. GSS/GCS; repeatable')
    parser.add_argument('--capture-statuses', action='store_true', help='Requires hook described in README; real/ablation only')
    parser.add_argument('--dry-run', action='store_true', help='Validate and print commands without measuring')
    args = parser.parse_args()
    args.main = args.main.expanduser().resolve()
    if not args.main.is_file(): parser.error(f'Cannot find {args.main}')
    args.time_bin = args.time_bin.expanduser().resolve()
    if not args.time_bin.is_file(): parser.error('Install GNU time (/usr/bin/time), or use --time-bin')
    if args.capture_statuses and args.suite not in ('real', 'ablation'):
        parser.error('--capture-statuses is restricted to real/ablation (avoid huge connected exports)')
    repeats = args.repeats if args.repeats is not None else (3 if args.suite in ('ablation','real') else 1)
    if repeats < 1: parser.error('--repeats must be positive')
    if args.suite == 'connected' and args.max_n < 1: parser.error('--max-n must be positive')
    args.snapshot = [p.expanduser().resolve() for p in args.snapshot]
    args.dependency_repo = [p.expanduser().resolve() for p in args.dependency_repo]
    for path in args.snapshot + args.dependency_repo:
        if not path.exists(): parser.error(f'Missing metadata source: {path}')
    found = []
    for item in args.inputs:
        item = item.expanduser().resolve()
        if item.is_file(): found.append(item)
        elif item.is_dir():
            if args.suite == 'synthetic': found.extend(sorted(item.rglob('gnp-n*-p*.g6')))
            elif args.suite == 'connected': found.extend(sorted(item.rglob('connected-simple-graphs-*.sparse6.s6')))
            elif args.suite == 'ablation': parser.error('For ablations supply explicit input files')
            else:
                # Match the original script: one file per dataset, edges preferred to mtx.
                for directory in [item, *sorted(p for p in item.iterdir() if p.is_dir())]:
                    for suffix in ('.edges', '.mtx', '.g6'):
                        path = directory/(directory.name+suffix)
                        if path.is_file(): found.append(path); break
        else: parser.error(f'Missing input: {item}')
    datasets = []
    names = set()
    for path in sorted(set(found)):
        name = path.name.removesuffix('.sparse6.s6') if path.name.endswith('.sparse6.s6') else path.stem
        if not re.fullmatch(r'[A-Za-z0-9_.-]+', name): parser.error(f'Unsupported dataset basename: {name}')
        info = {'name': name, 'path': str(path)}
        if args.suite == 'synthetic':
            match = re.fullmatch(r'gnp-n(\d+)-p(\d+)\.g6', path.name)
            if not match: parser.error(f'Unexpected Gnp filename: {path}')
            info.update(expected_n=int(match[1]), p=int(match[2])/100)
        elif args.suite == 'connected':
            match = re.fullmatch(r'connected-simple-graphs-(\d+)\.sparse6\.s6', path.name)
            if not match: parser.error(f'Unexpected connected filename: {path}')
            if int(match[1]) > args.max_n: continue
            info['expected_n'] = int(match[1])
        if name in names: parser.error(f'Duplicate dataset name: {name}')
        names.add(name); datasets.append(info)
    if not datasets: parser.error('No input datasets selected')
    datasets.sort(key=lambda x: (x.get('expected_n',0), x.get('p',0), x['name']))
    jobs = []
    rng = random.Random(args.seed)
    for repeat in range(1, repeats+1):
        for data in datasets:
            variants = list(VARIANTS) if args.suite == 'ablation' else ['full']
            if args.suite == 'ablation': rng.shuffle(variants)
            for variant in variants:
                command = [sys.executable, str(args.main), '-i', data['path'], '--disable-progress-bars']
                if args.suite in ('connected','real'): command.append('--exponential')
                command.extend(VARIANTS[variant])
                jobs.append({'data': data, 'repeat': repeat, 'variant': variant, 'command': command,
                             'run_id': f"{data['name']}--r{repeat:02d}--{variant}"})
    if args.dry_run:
        for job in jobs: print(shlex.join(job['command']))
        return 0
    output = (args.output or Path(f"benchmark-results/{args.suite}-{datetime.now().strftime('%Y%m%d-%H%M%S')}")).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    workdir = args.main.parent
    env = os.environ.copy(); env.update(LC_ALL='C', PYTHONHASHSEED=str(args.hash_seed))
    # Never accidentally reuse an export destination inherited from another run.
    env.pop('GRAPHOTAXY_STATUS_DIR', None)
    before = git_info(workdir)
    manifest = {'started_at': utc(), 'suite': args.suite, 'repeats': repeats,
        'arguments': vars(args), 'python': sys.version, 'executable': sys.executable,
        'platform': platform.platform(), 'machine': platform.machine(), 'cpu_count': os.cpu_count(),
        'packages': sorted([{'name': d.metadata['Name'], 'version': d.version} for d in importlib.metadata.distributions()], key=lambda d: d['name'] or ''),
        'git': before, 'dependency_repositories': [git_info(p) for p in args.dependency_repo],
        'environment': {k: env.get(k) for k in ['LC_ALL','PYTHONHASHSEED','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']},
        'time_version': capture([str(args.time_bin),'--version']),
        'main_sha256': sha256(args.main), 'snapshot': snapshot_paths(args.snapshot, output/'snapshot'),
        'datasets': datasets,
        'protocol': 'Sequential fresh processes. Whole input batch timed, including startup and exports. GNU time maximum RSS, not summed process-tree peak. No warm-up excluded.'}
    manifest['arguments'] = {k: str(v) if isinstance(v,Path) else [str(x) for x in v] if isinstance(v,list) else v for k,v in vars(args).items()}
    for system_file in ('/proc/cpuinfo','/proc/meminfo'):
        path=Path(system_file)
        if path.exists(): shutil.copyfile(path, output/path.name)
    write_json(output/'manifest.json',manifest)
    if before['status'].get('stdout','').strip():
        print('NOTE: Git working tree has changes; commit/status/diff recorded. Prefer a committed final version.', file=sys.stderr)
    for data in datasets:
        path=Path(data['path']); data['sha256']=sha256(path)
        if args.suite in ('connected','synthetic') or path.suffix in ('.g6','.s6'):
            print(f"Inspecting {path.name} (outside timing)...", flush=True)
            data['exact_stats']=graph6_stats(path)
            if data.get('expected_n',data['exact_stats']['n']) != data['exact_stats']['n']:
                raise ValueError(f'Filename/order mismatch: {path}')
    write_json(output/'manifest.json',manifest)
    write_json(output/'schedule.json',[{k:v for k,v in job.items() if k!='data'} for job in jobs])
    rows=[]; failed=False
    with (output/'measurements.csv').open('w',newline='',encoding='utf-8') as csv_file:
        writer=csv.DictWriter(csv_file,fieldnames=FIELDS);writer.writeheader();csv_file.flush()
        for index,job in enumerate(jobs,1):
            data=job['data']; run_dir=output/'runs'/job['run_id'];run_dir.mkdir(parents=True)
            timed=[str(args.time_bin),'-f','BENCH_TIME\t%e\t%U\t%S\t%M\t%x','-o',str(run_dir/'time.txt'),*job['command']]
            run_env=env.copy()
            if args.capture_statuses and job['variant'] in ('full','no_smart_order'):
                run_env['GRAPHOTAXY_STATUS_DIR']=str(run_dir/'statuses')
            write_json(run_dir/'command.json',{'argv':timed,'cwd':str(workdir),'export_dir':run_env.get('GRAPHOTAXY_STATUS_DIR'),'started_at':utc()})
            print(f"[{index}/{len(jobs)}] {job['run_id']}",flush=True)
            row={k:job[k] for k in ('variant','repeat','run_id')}
            row.update(suite=args.suite,name=data['name'],input=data['path'],sha256=data['sha256'],
                       exponential=args.suite in ('connected','real'),p=data.get('p',''))
            try:
                with (run_dir/'output.log').open('w',encoding='utf-8') as log:
                    result=subprocess.run(timed,cwd=workdir,env=run_env,stdout=log,stderr=subprocess.STDOUT)
                if result.returncode: raise ValueError(f'Process exited with status {result.returncode}')
                log_text=(run_dir/'output.log').read_text(encoding='utf-8',errors='replace')
                if re.search(r'\[WARNING\].*(?:crash|failed)|\[TRACE|\[DEBUG',log_text,re.I):
                    raise ValueError('Solver warning or debug traces found; inspect output.log')
                row.update(parse_output(log_text,(run_dir/'time.txt').read_text()))
                if args.suite in ('ablation','real') and row['graphs']!=1:
                    raise ValueError('Real/ablation inputs must each contain exactly one graph')
                exact=data.get('exact_stats')
                if exact:
                    if row['graphs']!=exact['graphs'] or row['reported_n']!=exact['n']:
                        raise ValueError('Reported count/order differs from input file')
                    row.update(exact)
                if 'GRAPHOTAXY_STATUS_DIR' in run_env:
                    exports=list((run_dir/'statuses').glob('*.json'))
                    if len(exports)!=1: raise ValueError('Missing status export; install README hook')
                row['status']='ok'
            except (OSError,ValueError) as exc:
                row.update(status='failed',error=str(exc));failed=True
                print(f"FAILED: {exc}. Log: {run_dir/'output.log'}",file=sys.stderr)
            write_json(run_dir/'result.json',row)
            writer.writerow(row);csv_file.flush();rows.append(row)
            # Fail fast: never launch hours of further runs with an incompatible parser.
            if failed: break
    summarise(rows,output)
    if args.capture_statuses and args.suite=='ablation':
        comparisons=compare_statuses(output,repeats,[d['name'] for d in datasets])
        if any(c['status']!='equal' for c in comparisons): failed=True
    after=git_info(workdir)
    write_json(output/'git-after.json',after)
    drift=[]
    if sha256(args.main)!=manifest['main_sha256']: drift.append('main.py changed')
    if after['commit']!=before['commit'] or after['diff']!=before['diff']: drift.append('Git commit or tracked working-tree diff changed')
    for data in datasets:
        if sha256(Path(data['path']))!=data['sha256']: drift.append(f"Input changed: {data['path']}")
    for entry in manifest['snapshot']:
        if not Path(entry['source']).exists() or sha256(Path(entry['source']))!=entry['sha256']:
            drift.append(f"Snapshot source changed: {entry['source']}")
    failed = failed or bool(drift)
    write_json(output/'completion.json',{'finished_at':utc(),'planned_runs':len(jobs),'completed_runs':len(rows),
               'successful_runs':sum(r['status']=='ok' for r in rows),'status':'needs_attention' if failed else 'ok','drift':drift})
    print(f'Results: {output}',flush=True)
    return 1 if failed else 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        raise SystemExit(1)
