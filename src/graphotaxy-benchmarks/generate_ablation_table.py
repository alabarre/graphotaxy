#!/usr/bin/env python3
"""Generate an algorithm2e-independent booktabs table from a new ablation CSV."""
import argparse
import csv
import json
from pathlib import Path
from benchmark_runner import VARIANTS, quartiles

LABELS = {'full':'full', 'no_smart_order':'no smart order',
          'no_class_propagations':'no class propagations',
          'no_fisc_propagations':'no FISC propagations',
          'no_recognizer_caches':'no recogniser caches'}


def escape(text):
    mapping={'\\':r'\textbackslash{}','_':r'\_','&':r'\&','%':r'\%', '#':r'\#',
             '$':r'\$','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    return ''.join(mapping.get(c,c) for c in text)


def cell(values, divisor=None, unit='', show_quartiles=True):
    q1, median, q3 = quartiles(values)
    if divisor is None:
        main=rf'${median:.2f}\,{unit}$'
        interval=rf'$[{q1:.2f},\,{q3:.2f}]$'
    else:
        main=rf'$\times {median/divisor:.1f}$'
        interval=rf'$[{q1/divisor:.1f},\,{q3/divisor:.1f}]$'
    return rf'\shortstack[r]{{{main} \\ {{\scriptsize {interval}}}}}' if show_quartiles else main


def generate(source, show_quartiles=True):
    groups={};seen=set()
    with source.open(newline='',encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            if row['suite']!='ablation': raise ValueError('Expected ablation measurements')
            if row['status']!='ok': raise ValueError('Failed run in CSV; do not silently omit it')
            key=(row['name'],row['variant'],int(row['repeat']))
            if key in seen: raise ValueError(f'Duplicate measurement: {key}')
            seen.add(key)
            groups.setdefault(row['name'],{}).setdefault(row['variant'],[]).append(row)
    if not groups: raise ValueError('Empty CSV')
    lines=[r'\begin{table}[htbp]',r'\centering',r'\begin{tabular}{llrr}',r'\toprule',
           r'Graph & Variant & Time & RAM \\',r'\midrule']
    counts=set()
    for index,(name,variants) in enumerate(groups.items()):
        if set(variants)!=set(VARIANTS): raise ValueError(f'Missing variants for {name}')
        repeat_ids={int(row['repeat']) for row in variants['full']}
        reference=variants['full'][0]
        for variant,rows in variants.items():
            if {int(row['repeat']) for row in rows}!=repeat_ids: raise ValueError(f'Unbalanced repetitions: {name}')
            if any((r['sha256'],r['total_classes'])!=(reference['sha256'],reference['total_classes']) for r in rows):
                raise ValueError(f'Different input hashes or class counts: {name}')
        counts.add(len(repeat_ids))
        if index: lines.append(r'\midrule')
        base_time=quartiles([float(r['total_wall']) for r in variants['full']])[1]
        base_ram=quartiles([float(r['max_rss_mib']) for r in variants['full']])[1]
        if base_time<=0 or base_ram<=0: raise ValueError('Non-positive baseline')
        for variant in VARIANTS:
            rows=variants[variant]
            timing=[float(r['total_wall']) for r in rows]
            memory=[float(r['max_rss_mib']) for r in rows]
            full=variant=='full'
            title=rf'\texttt{{{escape(name)}}}' if full else ''
            t=cell(timing,None if full else base_time,r'\mathrm{s}',show_quartiles)
            m=cell(memory,None if full else base_ram,r'\mathrm{MiB}',show_quartiles)
            lines.append(f'{title} & {LABELS[variant]} & {t} & {m} '+r'\\')
    if len(counts)!=1: raise ValueError('Different numbers of repetitions across graphs')
    n=next(iter(counts))
    if show_quartiles and n<3: raise ValueError('At least three repeats required for the quartile table; use --medians-only for smoke tests')
    lines += [r'\bottomrule',r'\end{tabular}',r'\caption{',
              r'Impact of the main {\graphotaxy} components.',
              f'Each configuration was run {n} times.',
              r'For each graph, the full configuration reports median elapsed time in seconds',
              r'and median maximum resident set size in MiB.',
              r'Other configurations report the ratio of their median to the corresponding full median.']
    if show_quartiles:
        lines += [r'Brackets give the first and third quartiles; for the other configurations,',
                  r'both quartiles are divided by the corresponding full median.',
                  r'These describe variation between runs, not confidence intervals.']
    lines += [r'Exponential-time recognisers are disabled in all configurations.',r'}',
              r'\label{tab:ablation}',r'\end{table}']
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--medians-only',action='store_true')
    args=parser.parse_args()
    try:
        completion_path = args.csv.parent / 'completion.json'
        completion = json.loads(completion_path.read_text(encoding='utf-8'))
        if completion.get('status') != 'ok' or completion.get('completed_runs') != completion.get('planned_runs'):
            raise ValueError('Campaign incomplete or needs attention; inspect completion.json')
        text=generate(args.csv,not args.medians_only)
        args.output.write_text(text,encoding='utf-8')
    except (KeyError,ValueError,OSError) as exc:
        parser.exit(1,f'ERROR: {exc}\n')
