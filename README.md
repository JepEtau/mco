
# MCO / MCoG: restoration

Recherche, utilisation du Machine Learning (IA) pour la restauration / le remaster des Mystérieuses Cités d'Or.
Utilisation de sources privées et à des fins pédagogiques.
J'effectue celà à titre personnel et n'en tire aucun revenu

il faut environ 8 heures à mon PC pour générer un épisode avec un modèle.
Je teste environ 15/20 workflow par épisode; 1 ou plusieurs modèles par workflow.
et mes prochaines expérimentations prendront environ 16 heures par épisode.


# Tasks

## Parse
Parse the database to generate an episode. Mainly used for debug
```sh
python parse_db.py --chapter g_debut
python parse_db.py --chapter g_debut --en
python parse_db.py --episode 1
```

## Audio
Generate the audio track for a specified episode or credit
```sh
python audio.py --chapter g_debut
python audio.py --chapter g_debut --en
python audio.py --chapter g_fin
python audio.py --episode 1
```




extract: extract each scene from progressive and resize to 640x480, h264, yuv420p


## Cheat sheet

### Installation
```sh
conda create -n m python==3.14
conda activate m
pip install -r requirements.txt
python install.py
```






### Tasks
(Not validated since refactoring)

- Simulate in lowres
```sh
python sim-lr.py --watermark --chapter g_debut
python sim-lr.py --watermark --chapter g_fin
python sim-lr.py --watermark --episode 1
```

- Simulate (1080p, no "frame replace"/upscale/deshake/color grading/geometry)
```sh
python sim.py --chapter g_debut
python sim.py --chapter g_fin
python sim.py --episode 1
```

- Upscale for comparisons
```sh
python upscale.py --chapter g_debut
python upscale.py --chapter g_fin
python upscale.py --episode 1
```

- Upscaled version used to remove dust and scratches
```sh
python dsr.py --chapter g_debut
python dsr.py --chapter g_fin
python dsr.py --episode 1
```

- Generate hr
```sh
python hr.py --chapter g_debut
python hr.py --chapter g_fin
python hr.py --episode 1
```

- Convert from DNxHD h264 video after stabilization for comparisons
```sh
python hr.py --chapter g_debut
python hr.py --chapter g_fin
python hr.py --episode 1
```

- Temporal filtering
```sh
python tf.py --chapter g_debut
python tf.py --chapter g_fin
python tf.py --episode 1
```

- Create symbolic links for color grading
```sh
python symlink.py --chapter g_debut
python symlink.py --chapter g_fin
python symlink.py --episode 1
```

- Color grading with DavinciResolve

- Validate geometry after color grading, print some stats
```sh
python geometry.py --chapter g_debut
python geometry.py --chapter g_fin
python geometry.py --episode 1
```

- Final
```sh
python final.py --chapter g_debut
python final.py --chapter g_fin
python final.py --episode 1
```
