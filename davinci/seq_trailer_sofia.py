#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Crea in DaVinci Resolve una sequenza (timeline) con una selezione delle clip
presenti nella cartella "trailer" del progetto "sofia".

Regole:
  - ogni scena dura al massimo 5 secondi (MAX_SEC);
  - nessuna scritta: non vengono aggiunti titoli/testi, vengono saltati i
    generatori di testo/titoli e le clip che hai segnato come "con scritte"
    (colore clip ESCLUDI_COLORE oppure parole chiave nel nome/keyword);
  - da ogni clip si prende il pezzo centrale (inizio e fine delle clip sono
    spesso dove compaiono cartelli e titoli).

Come usarlo:
  1. Copia questo file in
       Windows: %APPDATA%\\Blackmagic Design\\DaVinci Resolve\\Support\\Fusion\\Scripts\\Utility\\
       macOS:   ~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility/
  2. In Resolve: Workspace > Scripts > seq_trailer_sofia
     (oppure incollalo nella Console: Workspace > Console > Py3).
"""

# ---- impostazioni --------------------------------------------------------
PROGETTO = "sofia"
CARTELLA = "trailer"          # nome del bin (cercato anche nelle sottocartelle)
NOME_TIMELINE = "SEQ trailer sofia"
MAX_SEC = 5.0                 # durata massima di ogni scena
MIN_SEC = 1.0                 # clip più corte di così vengono saltate
MAX_CLIP = 0                  # 0 = tutte; altrimenti numero massimo di scene
ESCLUDI_COLORE = "Red"        # clip con questo colore nel Media Pool = escluse
PAROLE_SCRITTE = ("titolo", "title", "testo", "text", "scritta", "scritte",
                  "cartello", "lower third", "credits", "crediti", "logo")
# -------------------------------------------------------------------------


def get_resolve():
    try:
        return resolve  # noqa: F821  (definito quando gira dentro Resolve)
    except NameError:
        import DaVinciResolveScript as dvr
        return dvr.scriptapp("Resolve")


def trova_cartella(folder, nome):
    if folder.GetName().strip().lower() == nome.lower():
        return folder
    for sub in folder.GetSubFolderList() or []:
        trovata = trova_cartella(sub, nome)
        if trovata:
            return trovata
    return None


def ha_scritte(clip):
    tipo = (clip.GetClipProperty("Type") or "").lower()
    if any(t in tipo for t in ("title", "generator", "text", "fusion")):
        return True
    if ESCLUDI_COLORE and clip.GetClipColor() == ESCLUDI_COLORE:
        return True
    testo = " ".join([
        clip.GetName() or "",
        clip.GetMetadata("Keywords") or "",
        clip.GetMetadata("Comments") or "",
    ]).lower()
    return any(p in testo for p in PAROLE_SCRITTE)


def fps_clip(clip, fps_default):
    try:
        return float(clip.GetClipProperty("FPS")) or fps_default
    except (TypeError, ValueError):
        return fps_default


def frames_clip(clip):
    try:
        return int(clip.GetClipProperty("Frames"))
    except (TypeError, ValueError):
        return 0


def main():
    r = get_resolve()
    pm = r.GetProjectManager()
    progetto = pm.GetCurrentProject()
    if not progetto or progetto.GetName() != PROGETTO:
        progetto = pm.LoadProject(PROGETTO)
    if not progetto:
        print("Progetto '%s' non trovato." % PROGETTO)
        return

    mp = progetto.GetMediaPool()
    bin_trailer = trova_cartella(mp.GetRootFolder(), CARTELLA)
    if not bin_trailer:
        print("Cartella '%s' non trovata nel Media Pool." % CARTELLA)
        return

    fps_prog = float(progetto.GetSetting("timelineFrameRate") or 25)
    scene, saltate = [], []
    for clip in bin_trailer.GetClipList() or []:
        nome = clip.GetName()
        if "video" not in (clip.GetClipProperty("Type") or "").lower():
            saltate.append((nome, "non è una clip video"))
            continue
        if ha_scritte(clip):
            saltate.append((nome, "scritte/titoli"))
            continue
        fps = fps_clip(clip, fps_prog)
        tot = frames_clip(clip)
        if tot < MIN_SEC * fps:
            saltate.append((nome, "troppo corta"))
            continue
        durata = min(tot, int(MAX_SEC * fps))
        start = (tot - durata) // 2          # pezzo centrale della clip
        scene.append({"mediaPoolItem": clip,
                      "startFrame": start,
                      "endFrame": start + durata - 1})
        if MAX_CLIP and len(scene) >= MAX_CLIP:
            break

    if not scene:
        print("Nessuna clip utilizzabile in '%s'." % CARTELLA)
        return

    timeline = mp.CreateEmptyTimeline(NOME_TIMELINE)
    if not timeline:
        print("Impossibile creare la timeline (esiste già '%s'?)." % NOME_TIMELINE)
        return
    progetto.SetCurrentTimeline(timeline)
    mp.AppendToTimeline(scene)

    print("Timeline '%s' creata con %d scene (max %.0fs ciascuna)."
          % (NOME_TIMELINE, len(scene), MAX_SEC))
    for nome, motivo in saltate:
        print("  saltata: %s (%s)" % (nome, motivo))


main()
