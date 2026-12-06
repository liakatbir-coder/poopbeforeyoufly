"""
Poop Before You Fly
-------------------
How much CO2 a passenger saves by using the airport toilet before boarding.
Real physics (the Breguet range equation at the margin), public data, stated assumptions.

    streamlit run app.py
"""

from __future__ import annotations

import datetime as dt

import streamlit as st

from pbyf import constants as C
from pbyf import equivalents as EQ
from pbyf.aircraft import get_type, load_types
from pbyf.airports import fallback_distance_km, get_airport, load_airports
from pbyf.excreta import Personal
from pbyf.flight_input import CABIN_LABELS, CABINS, FlightInputError, parse_flight_number
from pbyf.flight_scenario import n_pax_typical, scenario
from pbyf.physics import flight_physics
from pbyf.tim_client import TimResult, lookup
from pbyf.uncertainty import personal

st.set_page_config(page_title="Poop Before You Fly", page_icon=":material/airline_seat_recline_normal:",
                   layout="centered")

UNKNOWN_TYPE = "unknown"
SEX_LABELS = {"unspecified": "Average of both", "female": "Women", "male": "Men"}


# ---------------------------------------------------------------------------
# Cached work
# ---------------------------------------------------------------------------
def tim_key() -> str | None:
    try:
        return st.secrets.get("TIM_API_KEY")
    except Exception:  # no secrets file locally
        return None


@st.cache_data(ttl=24 * 3600, max_entries=2000, show_spinner=False)
def cached_tim(carrier: str, number: int, origin: str, destination: str, date_iso: str,
               cabin: str, _key: str | None) -> TimResult:
    fn = parse_flight_number(f"{carrier}{number}")
    return lookup(fn, origin, destination, dt.date.fromisoformat(date_iso), cabin, _key)


@st.cache_data(max_entries=500, show_spinner=False)
def cached_personal(distance_km: float, person: Personal, aircraft: str | None):
    return personal(distance_km, person, aircraft)


@st.cache_data(max_entries=500, show_spinner=False)
def cached_scenario(distance_km: float, share: float, aircraft: str | None, n_pax: float | None,
                    pee_only: bool):
    return scenario(distance_km, share, aircraft, n_pax, pee_only)


def g(x: float) -> str:
    return EQ.fmt_mass_g(x)


def phone_line(co2_g: float) -> str:
    return (f":material/smartphone: The same CO₂ as charging an {C.PHONE_MODEL} "
            f"**{EQ.fmt_phone_charges(co2_g)}**.")


def result_box(headline: str, co2_g, fuel_g: float, mass_g: float, extra_lines: list[str]) -> None:
    """The result layout shared by 'you' and 'the flight': headline, range, three numbers."""
    with st.container(border=True):
        st.subheader(headline)
        st.markdown(f":gray[Likely {g(co2_g.p5)} to {g(co2_g.p95)}.]")
        m1, m2, m3 = st.columns(3)
        m1.metric("CO₂ not emitted", g(co2_g.median))
        m2.metric("Fuel not burned", g(fuel_g))
        m3.metric("Mass left behind", g(mass_g))
        st.markdown("  \n".join([phone_line(co2_g.median)] + extra_lines))


_MD_ESCAPE = str.maketrans({c: "\\" + c for c in "\\`*_[]<>#|~$"})


def md(text: str) -> str:
    """Registry text shown as plain words, not Markdown."""
    return text.translate(_MD_ESCAPE)


def fmt_num(x) -> str:
    if isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) >= 10_000:
        return f"{x:,.0f}"
    return f"{x:g}" if isinstance(x, float) else str(x)


def fmt_value(e: C.Entry) -> str:
    """One cell for value and unit; empty where the entry is a statement."""
    v, unit = e.value, "" if e.unit in ("", "-") else e.unit
    if v is None:
        return ""
    if isinstance(v, dict):
        s = ", ".join(f"{k} {fmt_num(x)}" for k, x in v.items())
    elif isinstance(v, (tuple, list)):
        s = (", " if "(" in unit else " to ").join(fmt_num(x) for x in v)
    else:
        s = fmt_num(v)
    return f"{s} {unit}".strip()


def domain(url: str) -> str:
    return url.split("//", 1)[-1].removeprefix("www.").split("/", 1)[0]


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("Poop before you fly!")
st.markdown(
    "**Whatever is in your bladder and bowel at the gate flies the whole way.** "
    ":gray[Go before you board and the plane carries less. Here is how much CO₂ that saves.]"
)

tab_flight, tab_method, tab_sources = st.tabs(["Your flight", "Method", "Assumptions & sources"])

airports = load_airports()
types = load_types()
type_options = [UNKNOWN_TYPE] + sorted(types, key=lambda c: types[c].name)


def type_label(code: str) -> str:
    return "Don't know" if code == UNKNOWN_TYPE else types[code].label


EMPTY_FORM = dict(f_flight="", f_origin=None, f_destination=None, f_aircraft=UNKNOWN_TYPE,
                  f_cabin="ECONOMY")


def try_example() -> None:
    """Fill the form with LH400 Frankfurt to New York, today."""
    st.session_state.update(EMPTY_FORM, f_date=dt.date.today(), f_flight="LH400", f_origin="FRA",
                            f_destination="JFK")


def start_over() -> None:
    """Empty the form and drop the result. Setting each value, rather than deleting the
    keys, makes the browser show the reset form too."""
    st.session_state.update(EMPTY_FORM, f_date=dt.date.today())
    st.session_state.pop("query", None)


def show_result(q: dict) -> None:
    """Result, personalisation and flight scenario for the looked-up flight."""
    tim: TimResult = q["tim"]
    if tim.confirmed:
        st.badge("Flight confirmed by Google", icon=":material/check:", color="primary")
    else:
        st.badge("Distance from the airports", icon=":material/near_me:", color="gray")
        if tim.status == "not_found":
            st.caption("Google doesn't know this flight. On a codeshare, try the operating airline's number.")
        elif tim.status == "error":
            st.caption("Google couldn't be reached.")
    st.markdown(f"**{q['flight']} · {q['origin']} → {q['destination']} · {q['date']:%d %b %Y} · "
                f"{q['distance']:,.0f} km**")

    if q["aircraft"]:
        ac = get_type(q["aircraft"])
        if ac.range_km < q["distance"]:
            st.warning(f"This flight is longer than the {ac.name}'s typical range "
                       f"({ac.range_km:,.0f} km), so the estimate assumes maximum take-off mass.",
                       icon=":material/warning:")

    # ----- personalise ------------------------------------------------------
    with st.expander("Personalise"):
        did = st.pills("Before boarding I…", ["peed", "pooed"], selection_mode="multi",
                       default=["peed", "pooed"])
        method = st.segmented_control(
            "Estimate it from", ["Typical amounts", "My own details", "Bathroom scale"],
            default="Typical amounts") or "Typical amounts"
        peed, pooed = "peed" in did, "pooed" in did
        kw = dict(pees=int(peed), poos=int(pooed))
        if method == "My own details":
            d1, d2 = st.columns(2)
            if peed:
                kw["pee_seconds"] = d1.number_input("How long did you pee? (seconds)", 1, 180, 20,
                                                    help="Most adults take about 20 seconds.")
                kw["sex"] = d1.segmented_control("Flow rate for", list(SEX_LABELS),
                                                 format_func=SEX_LABELS.get, default="unspecified") \
                    or "unspecified"
            if pooed:
                kw["stool_size"] = d2.segmented_control("Size", ["small", "typical", "large"],
                                                        default="typical") or "typical"
        elif method == "Bathroom scale":
            s1, s2, s3 = st.columns(3)
            before = s1.number_input("Before (kg)", 20.0, 300.0, 75.0, step=0.1, format="%.1f")
            after = s2.number_input("After (kg)", 20.0, 300.0, 74.6, step=0.1, format="%.1f")
            step = s3.number_input("Scale step (kg)", 0.01, 0.5, C.SCALE_STEP_KG, step=0.05)
            kw = dict(scale_before_kg=before, scale_after_kg=after, scale_step_kg=step)
            if after >= before:
                st.caption("No weight lost, so nothing saved.")
        person = Personal(**kw)

    # ----- your result ------------------------------------------------------
    nothing = not person.uses_scale and person.pees == 0 and person.poos == 0
    res = cached_personal(q["distance"], person, q["aircraft"])
    if nothing:
        with st.container(border=True):
            st.subheader("You didn't go, so you saved nothing")
            st.caption("The toilet on board doesn't help: the tank flies to the destination.")
    else:
        co2 = res.co2_g
        extra = []
        share = EQ.share_of_seat_pct(co2.median, tim.co2e_ttw_g_per_pax)
        if share is not None:
            extra.append(f":material/airline_seat_recline_extra: {share:.2f} % of the CO₂ Google "
                         f"assigns to your {CABIN_LABELS[q['cabin']].lower()} seat.")
        extra.append(f":material/public: If all ~{C.PASSENGERS_PER_YEAR / 1e9:.0f} billion air "
                     f"passengers a year did the same: "
                     f"**{EQ.round_sig(EQ.world_tonnes_per_year(co2.median)):,.0f} t** of CO₂.")
        result_box(f"You saved about {g(co2.median)} of CO₂", co2, res.fuel_g.median,
                   res.mass_kg.median * 1000, extra)

        with st.expander("Why is the range so wide?"):
            st.dataframe(
                [{"Factor": k, "Widens the range by": f"× {v:.2f}"} for k, v in res.budget.items()],
                hide_index=True)
            if not q["aircraft"]:
                st.caption("Aircraft considered: " + ", ".join(t.code for t in res.types)
                           + ". Pick yours to narrow the range.")

    # ----- flight scenario --------------------------------------------------
    st.header("What if more passengers went first?")
    share_pct = st.slider("Share of passengers who go before boarding", 0, 100, 50, step=5,
                          format="%d %%")
    typical_n = n_pax_typical(q["distance"], q["aircraft"])
    f1, f2 = st.columns([3, 2], vertical_alignment="center")
    know_n = f2.toggle("I know how many were on board")
    if know_n:
        n_pax = f1.number_input("People on board", 1, 900, int(round(typical_n)))
    else:
        n_pax = None
        f1.markdown(f"About **{typical_n:,.0f}** people on board :gray[(estimated)]")
    pee_only = st.toggle("The others only pee", help="One pee each instead of one pee and one poo.")
    sc = cached_scenario(q["distance"], float(share_pct), q["aircraft"],
                         float(n_pax) if n_pax else None, pee_only)
    if share_pct == 0:
        with st.container(border=True):
            st.subheader("Nobody goes, so nothing is saved")
    else:
        result_box(f"If {share_pct} % go first, the flight saves about {g(sc.co2_kg.median * 1000)} of CO₂",
                   sc.co2_kg.scaled(1000), sc.fuel_kg.median * 1000, sc.mass_kg.median * 1000, [])

    if tim.confirmed:
        st.caption("Flight data: [Google Travel Impact Model](https://travelimpactmodel.org), "
                   "CC BY-SA 4.0" + (f", model {tim.model_version}" if tim.model_version else "") + ".")
    st.button("Try another flight?", type="tertiary", icon=":material/restart_alt:", on_click=start_over)


# ---------------------------------------------------------------------------
# Tab 1: your flight
# ---------------------------------------------------------------------------
with tab_flight:
    # Enter would press the form's first button, which is the LH400 link below.
    with st.form("flight", border=False, enter_to_submit=False):
        c1, c2 = st.columns(2)
        flight_text = c1.text_input("Flight number", placeholder="e.g. LH400", key="f_flight",
                                    help="On a codeshare, use the number under 'operated by' "
                                         "on your boarding pass.")
        example = c1.form_submit_button("Try LH400 today", type="tertiary", on_click=try_example)
        date = c2.date_input("Date of departure", min_value=dt.date(2019, 1, 1), key="f_date",
                             max_value=dt.date.today() + dt.timedelta(days=330), format="YYYY-MM-DD")
        c3, c4 = st.columns(2)
        origin = c3.selectbox("From", list(airports), index=None, placeholder="Type a code or city",
                              format_func=lambda c: airports[c].label, key="f_origin")
        destination = c4.selectbox("To", list(airports), index=None, placeholder="Type a code or city",
                                   format_func=lambda c: airports[c].label, key="f_destination")
        c5, c6 = st.columns(2)
        aircraft = c5.selectbox("Aircraft (optional)", type_options, format_func=type_label,
                                key="f_aircraft")
        cabin = c6.selectbox("Cabin", CABINS, format_func=CABIN_LABELS.get, key="f_cabin",
                             help="Only used for Google's CO₂ per seat.")
        submitted = st.form_submit_button("Work it out", type="primary")

    if submitted or example:
        try:
            fn = parse_flight_number(flight_text)
            if not origin or not destination:
                raise FlightInputError("Pick both airports.")
            if origin == destination:
                raise FlightInputError("The two airports are the same.")
        except FlightInputError as e:
            st.error(str(e), icon=":material/error:")
            st.session_state.pop("query", None)
        else:
            with st.spinner("Looking up your flight…"):
                tim = cached_tim(fn.carrier, fn.number, origin, destination, date.isoformat(), cabin, tim_key())
            if tim.confirmed and tim.distance_km:
                distance = tim.distance_km
            else:
                distance = fallback_distance_km(get_airport(origin), get_airport(destination))
            st.session_state.query = dict(
                flight=str(fn), date=date, origin=origin, destination=destination,
                aircraft=None if aircraft == UNKNOWN_TYPE else aircraft, cabin=cabin,
                distance=float(distance), tim=tim)

    q = st.session_state.get("query")
    if q is None:
        st.caption("Nothing you enter is stored.")
    else:
        show_result(q)

# ---------------------------------------------------------------------------
# Tab 2: method
# ---------------------------------------------------------------------------
with tab_method:
    st.markdown(
        f"- Toilet waste stays in the aircraft's tank until the arrival gate, so only going "
        f"before boarding takes mass off the flight.\n"
        f"- The mass comes from typical amounts (Rose et al. 2015), your timed pee and stool "
        f"size, or your bathroom scale.\n"
        f"- The extra fuel follows from the Breguet range equation at the margin, with each "
        f"aircraft's drag and engine data from OpenAP (TU Delft), read at mid-flight mass. The "
        f"fuel load stays as planned, because airlines plan with standard passenger masses. "
        f"Each kg of fuel burned makes {C.CO2_PER_KG_FUEL} kg of CO₂.\n"
        f"- The distance is Google's Travel Impact Model estimate for your flight, or the great "
        f"circle × {C.DISTANCE_FALLBACK_FACTOR} if Google doesn't know it. If you don't pick an "
        f"aircraft, the app uses the types that usually fly that distance.\n"
        f"- Ranges are 90 % intervals from {C.MC_DRAWS:,} random draws over the amounts, the "
        f"aircraft, the load and the model error. The model error comes from comparing the "
        f"equation with OpenAP's full-flight simulation and Ryerson et al. (2015). Nothing is "
        f"tuned to match them.\n"
        f"- People on board are seats × a load factor of {C.LOAD_FACTOR} (Google). The flight "
        f"figure is compared with nobody going.\n"
        f"- A phone charge is {C.PHONE_CHARGE_WH} Wh from the socket for an {C.PHONE_MODEL} (US "
        f"EPA) at the EU average of {C.GRID_G_CO2E_PER_KWH} g CO₂e per kWh (EEA, 2025).")

    q = st.session_state.get("query")
    if q:
        with st.expander(f"{q['flight']} in numbers"):
            codes = [q["aircraft"]] if q["aircraft"] else [t.code for t in cached_personal(
                q["distance"], Personal(), None).types]
            rows = []
            for code in codes:
                fp = flight_physics(get_type(code), q["distance"])
                rows.append({
                    "Aircraft": fp.aircraft.label,
                    "Air time (h)": round(fp.t_air_h, 2),
                    "Take-off mass (t)": round(fp.mass.tow_kg / 1000, 1),
                    "L/D": round(fp.lift_to_drag, 1),
                    "Fuel per kg carried (g)": round(fp.fuel_per_kg * 1000, 1),
                })
            st.dataframe(rows, hide_index=True)

# ---------------------------------------------------------------------------
# Tab 3: assumptions & sources
# ---------------------------------------------------------------------------
with tab_sources:
    st.markdown("Every number the app uses and where it comes from. Select a row for its source.")
    group = st.segmented_control("Group", list(C.GROUPS), default=next(iter(C.GROUPS)),
                                 required=True, label_visibility="collapsed")
    entries = [C.REGISTRY[i] for i in C.GROUPS[group]]
    picked = st.dataframe(
        [{"ID": e.id, "Assumption": e.title, "Value": fmt_value(e)} for e in entries],
        hide_index=True, height="content", on_select="rerun", selection_mode="single-row",
        key=f"registry_{group}",
        column_config={"ID": st.column_config.TextColumn(width=52),
                       "Value": st.column_config.TextColumn(width="medium")})
    if picked.selection.rows:
        e = entries[picked.selection.rows[0]]
        with st.container(border=True):
            st.markdown(f"**{e.id}** {md(e.title)}  \n"
                        f"{md(fmt_value(e))} :gray-badge[{e.basis}]".strip())
            st.markdown(md(e.source) + (f" [{domain(e.url)}]({e.url})" if e.url else ""))
            if e.note:
                st.caption(md(e.note))
    st.markdown(
        "**Data**  \n"
        "- Flights, distances and CO₂ per seat: "
        "[Google Travel Impact Model](https://travelimpactmodel.org), CC BY-SA 4.0  \n"
        "- Aircraft performance: [OpenAP](https://github.com/TUDelft-CNS-ATM/openap), TU Delft  \n"
        "- Airports: [OurAirports](https://ourairports.com/data/), public domain  \n"
        "- Pee and poo amounts: [Rose et al. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4500995/)  \n"
        "- Validation: [Ryerson et al. 2015](https://iopscience.iop.org/article/10.1088/1748-9326/10/9/094002), "
        "CC BY 3.0  \n"
        "- Phone charging: [US EPA](https://www.epa.gov/energy/greenhouse-gas-equivalencies-calculator-calculations-and-references), "
        "public domain; electricity: [EEA](https://www.eea.europa.eu/en/analysis/indicators/greenhouse-gas-emission-intensity-of-1), "
        "CC BY 4.0")
    st.caption("Nothing you enter is stored. Your flight is sent to Google only to look it up.")
