# Benchmarks de graphotaxy

Ce dossier contient les trois campagnes révisées et la campagne reconstruite pour les graphes connexes simples. Aucun benchmark réel n'a été exécuté lors de la préparation de ces fichiers.

## Installation et premier essai

1. Extraire ce dossier, par exemple dans `src/benchmarks/`.
2. Activer l'environnement virtuel de graphotaxy et se placer dans `src/`, où se trouve `main.py`.
3. Vérifier que `/usr/bin/time` (paquet Debian `time`) est disponible. Les scripts utilisent Python 3.9+ et NetworkX, déjà nécessaire à graphotaxy.
4. Retirer les impressions `[TRACE]` / `[DEBUG]` et les anciens appels d'export JSON inconditionnels. Les traces invalident volontairement une mesure. Installer, si souhaité, l'export conditionnel décrit plus bas.

Les quatre scripts partagent `benchmark_runner.py` : conserver tous les fichiers ensemble. Ils ne changent pas le code ni les entrées de graphotaxy. Les chemins sont donnés en arguments, sans répertoire personnel codé en dur.

Depuis `src/`, commencer par un seul petit graphe réel :

```bash
bash benchmarks/benchmark-real-graphs.sh \
  "$HOME/Downloads/networkrepository/paper-1/ENZYMES_g297/ENZYMES_g297.edges" \
  --repeats 1 --output benchmark-results/smoke-real
```

Ce premier essai vérifie aussi la compatibilité avec les messages actuels de graphotaxy, dont les sources complètes ne sont pas incluses ici. En cas d'échec du parsing, conserver `runs/*/output.log` : aucune mesure manquante n'est remplacée par zéro ou par 1690.

Pour afficher les commandes sans exécuter graphotaxy, ajouter `--dry-run`. Cette option valide la sélection des fichiers, mais ne teste ni leur décodage ni le parsing des résultats.

`--main /chemin/vers/main.py` permet de lancer depuis un autre répertoire. Graphotaxy est toujours exécuté depuis le répertoire contenant ce `main.py`. `PYTHON=/chemin/vers/python` permet de choisir explicitement l'interpréteur ; sinon, les scripts utilisent `python3` de l'environnement actif.

## Les quatre campagnes

Les dossiers `--output` doivent être nouveaux. Aucun résultat ancien n'est écrasé ou ajouté silencieusement. Le nombre de répétitions est toujours réglable avec `--repeats`.

### Graphes réels

```bash
bash benchmarks/benchmark-real-graphs.sh \
  "$HOME/Downloads/networkrepository/paper-1" \
  --repeats 3 --output benchmark-results/real-final
```

Même convention de découverte que l'ancien script : chaque sous-dossier porte le nom du graphe et contient un fichier de même nom `.edges`, sinon `.mtx`, sinon `.g6`. Un seul format est retenu par graphe. On peut aussi passer plusieurs fichiers explicitement.

Les reconnaisseurs exponentiels sont activés. Trois répétitions par défaut. Aucun champ `category=TODO` artificiel. Les URL de provenance des graphes réels restent à documenter séparément : le script ne peut pas les déduire des fichiers locaux.

### Ablations

Donner des fichiers explicites, un graphe par fichier :

```bash
bash benchmarks/benchmark-ablation.sh \
  /chemin/ENZYMES_g297.edges \
  /chemin/insecta-ant-colony6.edges \
  /chemin/power-eris1176.mtx \
  --repeats 3 --capture-statuses --output benchmark-results/ablation-final
```

Les cinq configurations sont conservées : `full`, `no_smart_order`, `no_class_propagations`, `no_fisc_propagations`, `no_recognizer_caches`. Les reconnaisseurs exponentiels restent désactivés. Trois répétitions par défaut : ce compromis limite le coût, mais donne des quartiles encore peu précis ; cinq répétitions sont possibles si le temps disponible le permet. Les anciennes mesures sur insecta impliquaient déjà plusieurs heures pour certaines variantes : trois répétitions de toutes les variantes peuvent dépasser une journée.

À chaque répétition et pour chaque graphe, l'ordre des cinq variantes est mélangé avec une graine enregistrée (`--seed`, défaut 20261001). C'est une graine d'ordonnancement, pas une graine de génération des graphes ni des solveurs.

Avec `--capture-statuses`, les résultats complets de `full` et `no_smart_order` sont comparés classe par classe pour chaque répétition. Cette option exige le branchement décrit plus bas. Elle ne compare pas les variantes qui désactivent délibérément certaines propagations.

### Graphes aléatoires

```bash
bash benchmarks/benchmark-synthetic-gnp.sh \
  /chemin/vers/synthetic-erdos-renyi \
  --output benchmark-results/gnp-final
```

Découverte récursive de `gnp-n<N>-p<P>.g6` ; `p001` signifie 0.01, `p050` signifie 0.50. Les noms suivent la convention des fichiers fournis. Le script utilise les fichiers existants et ne génère aucun graphe.

Un processus par fichier, comme avant ; reconnaisseurs exponentiels désactivés ; une répétition par défaut. Le nombre de graphes, l'ordre et la moyenne exacte des arêtes sont calculés par lecture préalable des fichiers, hors chronométrage. Le nombre d'instances est conservé, pas supposé égal à 20.

Le temps par graphe est le temps total du lot divisé par le nombre d'instances. **Il ne s'agit pas de mesures individuelles des 20 graphes.** Les quartiles éventuellement obtenus avec `--repeats` décrivent les répétitions du lot, pas la dispersion entre graphes. Aucun changement implicite vers « un processus par instance », qui introduirait un démarrage complet pour chacun des 20 graphes.

### Graphes connexes simples

```bash
bash benchmarks/benchmark-connected-graphs.sh \
  /chemin/vers/graphes-connexes \
  --max-n 9 --output benchmark-results/connected-final
```

Découverte récursive de `connected-simple-graphs-<N>.sparse6.s6`, par ordre croissant, jusqu'à `--max-n` (9 par défaut). On peut aussi donner des fichiers individuellement.

Un processus par fichier ; reconnaisseurs exponentiels activés, conformément au protocole décrit dans le manuscrit ; une répétition par défaut. La commande de l'ancien script perdu n'est pas prétendue retrouvée à l'identique. On reconstruit le protocole à partir du manuscrit et du CSV.

Pour un essai court, utiliser `--max-n 4`. La lecture préalable est séquentielle et ne conserve pas toute la collection en mémoire. Elle vérifie le décodage, la simplicité, l'ordre et l'effectif rapporté par le logiciel ; elle ne certifie ni l'exhaustivité à isomorphisme près ni la provenance du générateur. La connexité et les effectifs des fichiers fournis ont déjà été contrôlés séparément.

## Figer et documenter l'environnement

Avant la campagne finale, enregistrer les corrections et le branchement d'export dans un commit, garder la machine aussi libre que possible et éviter de modifier code, données et dépendances pendant les mesures. Le script ne crée aucun commit.

Chaque campagne conserve automatiquement :

- commit, état du répertoire Git et diff des fichiers suivis ; contrôles du commit/diff en fin de campagne ;
- interpréteur Python, versions des distributions installées, système, CPU et mémoire de la machine ;
- version de GNU time, `PYTHONHASHSEED=0` par défaut et variables courantes de parallélisme ;
- chemins et SHA-256 des entrées, commandes exactes et ordre des exécutions ;
- un journal complet et un fichier de mesures GNU time par processus.

Les fichiers non suivis ne sont pas archivés automatiquement : leur liste apparaît dans l'état Git, mais un commit propre reste préférable. `PYTHONHASHSEED` fixe les hachages Python ; il ne fixe pas les générateurs aléatoires internes ni les graines de GSS/GCS. Aucun parallélisme ou nombre de threads de solveur n'est modifié par ces scripts.

Pour ISGCI et les autres fichiers utilisés sans version officielle, ajouter des arguments `--snapshot` (répétables) : les fichiers seront **copiés et hachés**, sans toucher aux originaux. Inclure le snapshot ISGCI, le DOT d'exclusion et les fichiers de métadonnées réellement chargés (inclusions réduites, équivalences, motifs, etc.). Exemple à adapter :

```bash
bash benchmarks/benchmark-connected-graphs.sh /chemin/graphes \
  --max-n 4 --output benchmark-results/smoke-connected \
  --snapshot /chemin/snapshot-isgci.xml \
  --snapshot /chemin/exclusion-graph.dot \
  --snapshot /chemin/metadonnees-utilisees \
  --dependency-repo /chemin/sources/glasgow-subgraph-solver \
  --snapshot /chemin/binaire/glasgow_subgraph_solver
```

`--dependency-repo` enregistre le commit, l'état et le diff du dépôt indiqué (GSS, GCS, etc.) ; `--snapshot` peut aussi copier son exécutable exact. Les commandes/options de compilation restent à noter manuellement si elles ne figurent pas dans le dépôt. Ne passer à `--snapshot` que les fichiers/répertoires utiles : une copie complète de tous les graphes ou de tous les dépôts peut être volumineuse. La redistribution future de ces copies doit respecter leurs licences.

Les jeux de graphes d'entrée sont hachés mais pas copiés automatiquement ; les conserver avec leurs sources pour l'archive finale. L'absence d'une option de métadonnées n'empêche pas un essai, mais ces informations seront alors absentes de l'archive.

## Export conditionnel des statuts

Pour garder les comparaisons sans exporter des centaines de milliers de JSON lors de la campagne des graphes connexes :

1. Copier `benchmark_status_export.py` à côté de `main.py`, donc dans `src/`.
2. Dans le module contenant `run_classification`, ajouter :

```python
from benchmark_status_export import export_if_requested
```

3. Dans `run_classification`, remplacer l'ancien bloc d'export temporaire par :

```python
                export_if_requested(self)
                self.update_classes_stats(self.classification)
```

L'appel doit rester avant l'incrément de `self.num_graphs`. Ne pas ajouter une seconde mise à jour des statistiques si elle existe déjà.

Sans variable d'environnement `GRAPHOTAXY_STATUS_DIR`, la fonction retourne immédiatement et n'écrit rien. Le runner définit cette variable seulement pour les mesures `full` et `no_smart_order` quand `--capture-statuses` est demandé (ou `full` dans la campagne réelle). Les chemins sont propres à chaque exécution.

La reconstruction des statuts reprend celle validée ensemble : positifs et ancêtres dans la fermeture transitive, négatifs et descendants. Les clés sont les représentants de classes du graphe réduit ; leur nombre peut différer du total ISGCI affiché par graphotaxy. Le contrôle porte sur les statuts finaux reconstruits et ne détecte pas nécessairement une contradiction transitoire supprimée auparavant.

L'export fait partie du processus chronométré. Si l'on veut mesurer sans cette petite surcharge, lancer une vérification séparée avec `--capture-statuses --repeats 1`, puis la campagne chronométrée sans cette option. Le manifeste indique la configuration choisie.

## Résultats et unités

- `manifest.json` : protocole, environnement, données et copies des métadonnées demandées.
- `schedule.json` : toutes les commandes planifiées et leur ordre.
- `measurements.csv` : une ligne par processus lancé, succès ou échec.
- `summary.csv` : médiane, Q1, Q3, IQR, minimum et maximum, par jeu et variante, sur les exécutions réussies. Vérifier `completion.json` avant d'utiliser ce résumé : il peut être partiel.
- `runs/<identifiant>/output.log`, `time.txt`, `command.json`, `result.json` : preuves brutes de chaque mesure.
- `classification-comparisons.json` : comparaison des deux ordres, si demandée pour l'ablation.
- `completion.json` : statut final, nombre de mesures terminées et modifications détectées.

Les quartiles utilisent `statistics.quantiles(..., method="inclusive")` : interpolation linéaire aux positions `(n-1)*p`. Une répétition donne Q1=Q3=médiane pour le résumé technique ; ce n'est pas une estimation de variabilité. Les répétitions ne suppriment pas l'effet des caches du système d'exploitation. Aucun échauffement n'est exécuté ou exclu automatiquement. Les caches applicatifs démarrent dans un nouveau processus à chaque mesure.

`max_rss_kib` contient la valeur de GNU time sous Linux, et `max_rss_mib` sa division par 1024, sans troncature. C'est le maximum RSS rapporté par GNU time, **pas le maximum de la somme des mémoires des processus simultanés**. Les sous-processus terminés et attendus peuvent contribuer à cette statistique, mais leurs pics ne sont pas additionnés. Employer cette définition dans le manuscrit, pas « mémoire totale de l'arbre de processus ».

Le chronométrage englobe le démarrage, les reconnaissances, les propagations et les sorties/exports du processus. La préparation des métadonnées et le calcul des statistiques des fichiers sont hors mesure. Pour les lots, `wall_per_graph` est amorti sur tout le lot.

Les colonnes principales sont communes aux quatre campagnes. **Ce schéma CSV est nouveau** : les anciens scripts de figures qui attendent `max_rss_mb`, `instances` ou `total_wall` directement dans un CSV agrégé doivent être adaptés. Les anciennes sorties ne sont pas modifiées. Les compteurs auxiliaires absents des sorties restent vides ; les champs indispensables (effectifs, couverture, temps, RSS) sont obligatoires.

Au premier échec du processus, avertissement de crash du solveur ou résumé indispensable manquant, la campagne s'arrête avec un code non nul. Les journaux et mesures précédentes restent disponibles. En cas d'interruption, un `completion.json` absent signifie que la campagne n'est pas terminée. Il n'y a pas de reprise automatique : choisir ensuite un nouveau dossier pour une nouvelle campagne ; ne pas mélanger des campagnes de versions différentes.

## Tableau d'ablation LaTeX

Après une campagne complète :

```bash
python3 benchmarks/generate_ablation_table.py \
  benchmark-results/ablation-final/measurements.csv table-ablation.tex
```

Puis dans le manuscrit :

```latex
\input{table-ablation.tex}
```

Le package `booktabs` suffit. La ligne `full` donne les médianes absolues en secondes et MiB. Les autres lignes donnent les **rapports des médianes**, et non les médianes des rapports appariés. Les intervalles `[Q1,Q3]` figurent sous les valeurs ; pour les variantes, ils sont divisés par la médiane `full`. Ils décrivent la dispersion des répétitions, pas un intervalle de confiance ni une incertitude complète sur un rapport. Les ratios mémoire utilisent les mesures non tronquées.

`--medians-only` produit une version plus compacte (notamment pour un essai d'une seule répétition). Les quartiles restent dans `summary.csv`. Le générateur exige le fichier voisin `completion.json` avec un statut `ok`, et refuse les mesures échouées, variantes manquantes, répétitions déséquilibrées et mélanges d'empreintes pour un même graphe. Il lit ce nouveau format de CSV, pas les anciennes mesures provisoires.

## À conserver pour la soumission

Le commit de code, les fichiers d'entrée, les dossiers des quatre campagnes, les métadonnées réellement utilisées, les sources/versions des dépendances identifiables et les commandes de compilation connues. Refaire ensuite les figures et les textes à partir des résultats finaux. Aucune publication Zenodo ni modification du dépôt distant n'est effectuée par ces scripts.
