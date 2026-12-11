"""German for the refusals agents and the owner see (the dashboard shows the owner's language: ai-serve's settings
format sends them as errors_i18n). English is the source; a message missing here stays English."""
DE = {
    "give the folder's full path (e.g. /home/you/Documents)": "gib den vollständigen Pfad des Ordners an (z. B. /home/du/Dokumente)",
    "there is no folder at this path": "unter diesem Pfad gibt es keinen Ordner",
    "a system folder can't be opened": "ein Systemordner kann nicht freigegeben werden",
    "the whole home folder can't be opened -- pick a folder inside it, e.g. Documents":
        "der ganze Benutzerordner kann nicht freigegeben werden – wähle einen Ordner darin, z. B. Dokumente",
    "hidden folders (names starting with a dot) can't be opened":
        "versteckte Ordner (Namen mit Punkt am Anfang) können nicht freigegeben werden",
    "this folder is already open": "dieser Ordner ist schon freigegeben",
    "at most 50 folders": "höchstens 50 Ordner",
    "expected a list of paths": "erwartet wird eine Liste von Pfaden",
}


def de(message: str) -> str:
    return DE.get(message, message)
