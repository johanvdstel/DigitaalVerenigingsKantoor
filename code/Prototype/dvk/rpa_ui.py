"""Small polling view. The supervisor owns the attempt even without any viewers."""
from datetime import datetime
from pathlib import Path

import streamlit as st

from .no_show import TZ

from . import rpa_application as app, rpa_state as state
from .export_metadata import read_export_metadata
from .sportlink_exports import EXPORT_FILENAMES

STEPS = dict(prepare="Werkruimte voorbereiden", runtime="Playwright starten", chrome="Chrome openen",
             login="Aanmelden", navigate="Zoekscherm openen", filters="Filters instellen",
             season="Seizoen controleren", search="Zoeken", columns="Kolommen instellen",
             columns_verified="Kolommen bevestigd", download="Downloaden", validate_file="Bestand controleren",
             file_ready="Bestand gecontroleerd", validate_set="Exportset controleren",
             logout="Afmelden en opruimen", cleanup="Opruimen", handoff="Overdragen")
ADVICE = {
    "PLAYWRIGHT_VERSION": "De Playwright-versie wijkt af. Herstel de DVK-installatie.",
    "PLAYWRIGHT_UNAVAILABLE": "Playwright ontbreekt. Herstel de DVK-installatie.",
    "CHROME_MISSING": "Installeer Google Chrome lokaal om op te halen.",
    "CHROME_START_FAILED": "Chrome kon niet starten. Controleer de installatie en uitvoeringsrechten.",
    "STALE": "De set, map of geldigheidsperiode is gewijzigd. Controleer de bestemming en haal opnieuw op.",
    "RESTORED": "Publicatie niet voltooid. De eerdere set is behouden of hersteld.",
    "PUBLICATION_CHECK": "Publicatie vastgesteld na een storing. Controleer de exportmap op opruimresten.",
    "OWNER_LOST": "DVK werd afgesloten. Start zo nodig een nieuwe poging.",
    "FORCED": "Het proces moest worden gestopt. Controleer uw Sportlink-sessie.",
    "CANCELLED": "De poging is afgebroken.",
    "INVALID_RESULT": "De overdracht kon niet worden gecontroleerd. Haal de set opnieuw op.",
    "LOGIN_TIMEOUT": "De aanmelding duurde te lang. Start opnieuw en meld u tijdig aan.",
    "SESSION_LOST": "De Sportlink-sessie is verlopen. Start opnieuw.",
}


def startup():
    try:
        app.recover()
    except app.ERRORS:
        st.warning("RPA-herstel is nog niet afgerond. Controleer Databronnen.")


def _moment(value):
    return value.astimezone(TZ).strftime("%d-%m-%Y %H:%M:%S")


def destination(directory):
    path = Path(directory)
    st.caption(f"Doelmap · {path.name or path}", help=str(path))


def freshness():
    try:
        directory = app.default_export_directory()
        with app.export_access(directory):
            meta, _ = read_export_metadata(directory)
    except app.ERRORS:
        meta = None
    if not meta:
        st.caption("Actualiteit gepubliceerde exportset onbekend.")
        return
    stamp = _moment(meta.exported_at) if meta.exported_at else "onbekend"
    origin = {"rpa": "Automatisch", "manual": "Handmatig"}.get(meta.origin, "Onbekend")
    st.caption(f"Gepubliceerde set · {origin} · export {stamp} · seizoen {meta.season_id or 'onbekend'}"
               f" · gepubliceerd {_moment(meta.published_at)}")
    st.caption(" · ".join(f"{name}: {meta.record_counts[k]}" for k, name in EXPORT_FILENAMES.items()))


def _details(row):
    if row.get("activated"):
        return "Alle vijf exportbestanden verwerkt"
    if row.get("outcome") == "gepubliceerd":
        return "Alle vijf exportbestanden gepubliceerd"
    step = STEPS.get(row.get("step"), "Voorbereiden")
    file = EXPORT_FILENAMES.get(row.get("dataset"), "")
    return f"{file} · {step}" if file else step


ADVICE.update({
    "CONFIG": "Controleer de broninstellingen en API-toegang.",
    "CSV": "Controleer de vijf CSV-bronnen en de configuratie in Databronnen.",
    "VOLUNTEERS": "Vrijwilligers kon niet worden verwerkt. Controleer de taakcodes en API-toegang.",
    "PROGRAM": "Programma kon niet worden verwerkt. Controleer de wedstrijden en API-toegang.",
    "STORAGE": "Opslaan is mislukt. Controleer de lokale opslag en de exportmap.",
    "PREPARATION": "De voorbereiding is onderbroken. Controleer de installatie.",
})


def result(row):
    if row.get("activated"):
        st.success("De nieuwe planning is gestart.")
        return
    cancelled = row["outcome"] == "afgebroken"
    message = "De poging is afgebroken." if cancelled else "De nieuwe planning kon niet worden gestart."
    if row.get("previous"):
        message += " Je bestaande planning is behouden."
    if row.get("published"):
        message += " De nieuwe exportbestanden blijven opgeslagen."
    st.warning(message)
    if row["code"] == "CANCELLED" and "LOGOUT_FAILED" in row["cleanup"]:
        st.warning("De afmelding bij Sportlink kon niet worden bevestigd.")
    elif row["code"] != "CANCELLED":
        st.info(ADVICE.get(row["code"], "Controleer Sportlink en de exportmap.") + " Start zo nodig opnieuw.")
    if row["cleanup"]:
        st.warning("Controleer de afmelding en opruiming in Sportlink.")


@st.fragment(run_every=1)
def progress(aid):
    try:
        app.recover()
        item = state.active()
        if not item or item["id"] != aid:
            st.rerun()
        phase = item["phase"]
        if phase == "blocked" or item.get("code") == "RECOVERY_REQUIRED":
            st.error("Herstel vereist. Controleer de processen en exportmap voordat je verdergaat.")
            return
        if phase == "activating":
            st.info("De nieuwe planning wordt voorbereid.")
            return
        if phase in ("starting", "running") and not item.get("manual"):
            event = app.progress(item)
            number = event.get("number", 0)
            if event.get("step") == "login":
                st.info("Meld je aan bij Sportlink.")
            elif number and event.get("step") not in {"validate_set", "logout", "cleanup", "handoff"}:
                st.progress(number / 5, text=f"Sportlink-gegevens ophalen ({number} van 5).")
            else:
                st.info("De brongegevens worden vernieuwd.")
        else:
            st.info("De brongegevens worden vernieuwd.")
        if item.get("plan", {}).get("previous"):
            st.caption("Je bestaande planning blijft behouden tot de nieuwe planning klaar is.")
        if (state.attempt_path(aid) / "cancel.request").exists():
            st.info("Bezig met afbreken en opruimen.")
        elif st.button("Afbreken", key="cancel-" + aid):
            app.cancel(aid)
            st.rerun()
    except app.ERRORS:
        st.warning("Controleer de voortgang en de toegang tot de exportmap.")


def render(directory):
    try:
        with st.expander("Laatste tien exportpogingen"):
            for row in state.history():
                details = _details(row)
                if "published" in row:
                    details += (" · exports gepubliceerd" if row["published"] else " · niet gepubliceerd")
                    details += (" · planning gestart" if row["activated"] else " · planning niet gestart")
                st.caption(f"{_moment(datetime.fromisoformat(row['ended']))} · {row['outcome']} · {details} · "
                           f"{row['code'] or 'OK'} · {row['id']} " + " ".join(row["cleanup"]))
    except app.ERRORS:
        st.error("De historie is niet beschikbaar. Controleer de toegangsrechten.")
