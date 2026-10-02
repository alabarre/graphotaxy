"""Optional graphotaxy hook; no I/O unless GRAPHOTAXY_STATUS_DIR is set."""
import json
import os
from pathlib import Path


def export_if_requested(analyzer):
    destination=os.environ.get('GRAPHOTAXY_STATUS_DIR')
    if not destination:
        return
    positive=set(analyzer.classification.positive_nodes())
    negative=set(analyzer.classification.negative_nodes())
    known_positive=positive.copy()
    known_negative=negative.copy()
    for class_id in positive:
        known_positive.update(analyzer.tc_isgci.predecessors(class_id))
    for class_id in negative:
        known_negative.update(analyzer.tc_isgci.successors(class_id))
    conflicting=known_positive & known_negative
    if conflicting:
        raise ValueError(f'Conflicting final classification: {sorted(conflicting)}')
    statuses={class_id: 'true' if class_id in known_positive else 'false' if class_id in known_negative else 'unknown'
              for class_id in sorted(analyzer.tc_isgci)}
    folder=Path(destination)
    folder.mkdir(parents=True,exist_ok=True)
    filename=folder/f'graph-{analyzer.num_graphs+1}.json'
    if filename.exists():
        raise FileExistsError(filename)
    filename.write_text(json.dumps(statuses,indent=2)+'\n',encoding='utf-8')
