"""Small polling view. The supervisor owns the attempt even without any viewers."""
import streamlit as st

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
    stamp = meta.exported_at.strftime("%d-%m-%Y %H:%M %Z") if meta.exported_at else "onbekend"
    st.caption(f"Gepubliceerde set · {meta.origin} · export {stamp} · seizoen {meta.season_id or 'onbekend'}"
               f" · gepubliceerd {meta.published_at:%d-%m-%Y %H:%M %Z}")
    st.caption(" · ".join(f"{name}: {meta.record_counts[k]}" for k, name in EXPORT_FILENAMES.items()))


def label(item, event, history):
    if not item:
        return "Beëindigd" if history else "Gereed"
    if item["phase"] == "waiting":
        return "Wacht op bevestiging"
    if item["phase"] == "publishing":
        return "Publiceren"
    return "Aanmelden" if event.get("step") == "login" else "Bezig"


def _details(row):
    step = STEPS.get(row.get("step"), "Voorbereiden")
    file = EXPORT_FILENAMES.get(row.get("dataset"), "")
    return f"{file} · {step}" if file else step


def _render(directory):
    item = state.active()
    history = state.history()
    last = history[0]["id"] if history else None
    key = "rpa-last-display"
    changed = key in st.session_state and st.session_state[key] != last
    st.session_state[key] = last
    if changed:
        st.rerun()
    event = {}
    if item and item["phase"] == "running":
        event = app.progress(item)
    title = label(item, event, history)
    st.markdown(f"**Sportlink-exportbestanden ophalen · {title}**")
    if item:
        aid = item["id"]
        phase = item["phase"]
        if phase in ("starting", "running"):
            if title == "Aanmelden":
                st.info("Meld u één keer aan in het nieuwe Chrome-venster. Laat Mijn overzicht open.")
            number = event.get("number", 0)
            st.progress(number / 5, text=f"{number} van 5 · {_details(event)}")
            if (state.attempt_path(aid) / "cancel.request").exists():
                st.info("Bezig met afbreken en opruimen.")
            elif st.button("Afbreken", key="cancel-" + aid):
                app.cancel(aid)
                st.rerun()
        elif phase == "waiting":
            st.write(f"Seizoen {item['season']} · export {item['exported']} · doelmap {item['directory']}")
            for k, name in EXPORT_FILENAMES.items():
                st.caption(f"{name} · {item['counts'][k]} records · {item['signals'].get(k, 0)} meldingen")
            st.warning("Publiceren vervangt de vijf bestanden samen. De geladen planning blijft ongewijzigd.")
            if st.button("Publiceren", key="publish-" + aid, type="primary"):
                with st.spinner("Publiceren"):
                    app.decide(aid, True)
                st.rerun()
            if st.button("Verwerpen", key="discard-" + aid):
                app.decide(aid, False)
                st.rerun()
        elif phase == "publishing" and not item.get("code"):
            st.info("De volledige set wordt gepubliceerd.")
        else:
            st.error("Beëindiging, opruiming of herstel is niet bevestigd. Start geen nieuwe poging."
                     " Controleer het herstel van de exportmap en neem zo nodig contact op met beheer.")
            if phase != "blocked" and st.button("Herstel controleren", key="settle-" + aid):
                app.recover()
                st.rerun()
    else:
        if history:
            row = history[0]
            st.write(f"Laatste poging {row['outcome']} · {_details(row)}")
            if row["outcome"] == "gepubliceerd":
                st.success("Set gepubliceerd. Kies Brongegevens vernieuwen om deze in te lezen.")
            if row["code"]:
                st.warning(ADVICE.get(row["code"], "Controleer Sportlink en de exportmap. "
                                      "Gebruik zo nodig handmatige import.") + " (" + row["code"] + ")")
            if row["cleanup"]:
                st.error("Controleer de afmelding en opruiming: " + ", ".join(row["cleanup"]))
        if st.button("Ophalen", key="rpa-start", disabled=directory is None):
            app.start()
            st.rerun()
    if history:
        with st.expander("Laatste tien exportpogingen"):
            for row in history:
                st.caption(f"{row['ended']} · {row['outcome']} · {_details(row)} · "
                           f"{row['code'] or 'OK'} · {row['id']}")


@st.fragment(run_every=1)
def render(directory):
    try:
        _render(directory)
    except app.ERRORS:
        st.error("De RPA-status of exportmap is niet beschikbaar. Controleer de locatie en toegangsrechten.")
