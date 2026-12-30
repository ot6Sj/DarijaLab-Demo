# DarijaLab · édition de démonstration

Analyse explicable de l’alternance entre darija marocaine latine et français. Le service FastAPI fournit l’interface React compilée, l’API et les figures à la racine d’un même domaine. Aucune clé, aucun serveur Vite, aucun GPU ni appel à une API de prédiction. Les modèles et les polices restent dans le paquet. Les bibliothèques Python s’installent séparément.

## Windows 64 bits

Décompresser toute l’archive dans un chemin court accessible en écriture, par exemple C:\Demo. Utiliser Python 3.12 x64 avec le lanceur py. Depuis le répertoire qui contient ce fichier, exécuter dans PowerShell

~~~powershell
.\setup.bat
.\start.bat
~~~

Un double-clic sur start.bat lance aussi l’installation si nécessaire. Prévoir Internet pour cette première installation et plusieurs Go de stockage pour les bibliothèques scientifiques. Les versions exactes sont dans requirements.txt. L’installation refuse un environnement incohérent. Si une distribution manque sur le miroir utilisé, choisir un miroir qui fournit les mêmes versions et la roue CPU compatible. Ne pas ouvrir les modèles joblib avec une autre version de scikit-learn sans contrôler les prédictions.

Ouvrir [DarijaLab](http://127.0.0.1:8765/) si le navigateur ne démarre pas. Le premier accès aux réseaux peut prendre quelques secondes. Laisser la console ouverte. Ctrl+C arrête le service. Après installation, la démonstration locale fonctionne hors connexion.

Pour changer de port et contrôler l’état, lancer la première commande puis utiliser le second bloc dans une autre console.

~~~powershell
$env:PORT = "8787"
.\start.bat
~~~

~~~powershell
Invoke-RestMethod http://127.0.0.1:8787/api/health
~~~

Le contrôle renvoie status = ok et 20 configurations, dont 18 pour les mots. Le registre vérifie la présence des fichiers au lancement. Chaque chargement contrôle aussi l’empreinte du modèle. Le mode local crée au premier lancement une base SQLite vide dans runtime/studio. Les messages ajoutés et les sauvegardes y persistent. Pour désactiver Studio, définir $env:DEMO_STUDIO = "0" avant le lancement. Ne jamais partager une copie du dossier runtime.

## Démonstration

1. Dans Analyse, essayer « wach nta ca va pas ». Parcourir le fil avec les flèches. Cliquer sur un mot pour afficher les contributions.
2. Ouvrir Comparaison avec Alt+M. Essayer « la ma bghitch » et « la voiture est rouge ».
3. Dans Exploration, ouvrir Arabizi, Hybrides, Bascules puis Humain vs Machine. Le défi garde les décisions du participant en mémoire de page.
4. Dans Corpus, choisir des textes de démonstration ou un petit CSV UTF-8. Le navigateur lit le fichier et transmet les lignes à analyser au serveur DarijaLab. Ne transmettre aucun contenu confidentiel sur un serveur partagé.
5. Dans Recherche, examiner les résultats archivés, les courbes et les 16 figures. Alt+P active la présentation. Échap permet d’en sortir.

## Conteneur Docker Linux x86-64

Construire l’image depuis le dossier extrait. Le contexte autorise uniquement les fichiers utiles. Le processus s’exécute sans privilèges et le studio persistant est désactivé. Le port hôte ci-dessous reste limité à la machine de démonstration.

~~~powershell
docker build -t darijalab-demo .
docker run --rm --name darijalab-demo -p 127.0.0.1:8765:8765 --memory=2g --cpus=2 darijalab-demo
~~~

L’image utilise Python 3.12 et la roue Linux CPU de PyTorch. La construction nécessite l’accès aux index Python et aux dépôts de l’image de base. Le HEALTHCHECK interroge /api/health. Pour un autre port interne, adapter à la fois PORT et la redirection Docker.

## Hébergement sur un service web

- Déployer uniquement le contenu du paquet, à la racine du domaine. Préférer le Dockerfile avec un seul processus. Sans Docker, installer les versions de requirements.txt sous Python 3.12 puis utiliser python -B -X utf8 run.py.
- Définir HOST=0.0.0.0, OPEN_BROWSER=0 et DEMO_STUDIO=0. Conserver le PORT fourni par la plateforme. La valeur par défaut est 8765. Le lanceur désactive systématiquement Studio sur une adresse non locale.
- Configurer GET /api/health comme sonde, avec un délai de démarrage de 90 secondes. Conserver l’en-tête Host public au niveau du proxy. Servir l’interface et /api sur la même origine. Prévoir HTTPS, contrôle d’accès pour le jury et limitation de débit. Le service ne fournit pas d’authentification.
- Prévoir au minimum opérationnel conseillé 1 Gio de RAM pour le serveur seul et privilégier 2 Gio et 2 vCPU pour la démonstration. Éviter les réplicas multiples sur une petite instance. Le navigateur et la construction de l’image ont leurs propres besoins. La limite basse n’a pas été testée sous contrainte mémoire.
- Le serveur traite les calculs de modèles sous verrou. Les réseaux chargent PyTorch au premier appel et le cache conserve au plus trois modèles. Un changement fréquent de modèle peut occasionner des rechargements. Aucun historique de texte n’est écrit par l’analyseur. Vérifier séparément la politique de journalisation de l’hébergeur.

## Modèles et interprétation

E0 applique les règles. E1, E2, E3 et E3B sont les pipelines linéaires V4 et V5. E4 est le CRF, E5 le BiLSTM, E6 le CNN de caractères avec BiLSTM. Les réseaux comprennent aussi E6V5_43, E7V5 avec décodage de Viterbi et UNIV5. E8V4 et E8V5 estiment directement les frontières. Les variantes sont conservées car elles sont toutes sélectionnables. Les fichiers joblib et pt embarquent les transformations ou vocabulaires nécessaires. Les paramètres de seuil E8 figurent dans le modèle. Ne charger que des artefacts de confiance.

E1 V5 reste la sélection de démonstration. Les résultats du lot humain consulté pendant le développement sont exploratoires. Les résultats internes mesurent un accord avec une supervision faible. Les scores scientifiques proviennent de la campagne historique et les temps affichés dans l’atelier correspondent à l’inférence courante. Les décisions du défi interactif ne constituent pas une nouvelle évaluation scientifique.

## Crédits et périmètre

Dictionnaires dérivés de DODa, Aissam et Hamza, avec les conditions non commerciales détaillées dans DODa-license.txt. Dictionnaires français issus notamment de Grammalecte 7.5, Olivier R. et contributeurs, voir French-license.txt. Les travaux de recherche utilisent aussi [Universal Dependencies French GSD](https://github.com/UniversalDependencies/UD_French-GSD), annotations CC BY-SA 4.0. Les données brutes ne sont pas distribuées. THIRD_PARTY.txt regroupe les licences des composants web et des polices. Les paquets Python gardent leurs licences respectives à l’installation. Vérifier les conditions de diffusion avant tout hébergement public ou usage commercial.

MANIFEST.csv répertorie les chemins, les rôles, les tailles et les empreintes SHA-256 des fichiers livrés. Le manifeste s’identifie lui-même sans empreinte récursive. models/lock.json est le verrou d’origine des poids. Le paquet ne contient ni conversations privées, ni base d’annotation historique, ni corpus d’entraînement, ni programme d’apprentissage.