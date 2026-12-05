# Poop Before You Fly

How much CO₂ do you save by using the airport toilet before you board? Enter your flight
number, date and airports, and the app gives your saving with an honest range.

Planes keep toilet waste in a tank until they land, so whatever is in you at the gate
flies the whole way. Going before boarding takes it off the plane. The extra fuel comes
from the Breguet range equation at the margin: an airliner burns a steady 2 to 3 % of any
extra mass for every hour it flies. Aircraft data come from OpenAP (TU Delft), flight
distances from Google's Travel Impact Model, and amounts from published studies. A
5,000-run Monte Carlo covers everything uncertain, plus a model band measured against two
independent aircraft models. The answer is never tuned to match them.

The app also asks what would happen if x % of the passengers on your flight had gone
first, with a slider, an editable passenger count and an "others only pee" toggle.

For one pee and one poo, a 600 km hop saves about 30 g of CO₂, a two-hour flight about
65 g and a 9,000 km long-haul flight about 280 g. Half a planeload going first saves a few
kilograms on a short flight and tens of kilograms on a long one.

## Run it locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Without a Google key the app still works and uses the great-circle distance between the
airports × 1.052. To use Google's Travel Impact Model, put the key in
`.streamlit/secrets.toml`, which is never committed:

```toml
TIM_API_KEY = "your-key"
```

## Credits and licences

- Flight data: Google Travel Impact Model, CC BY-SA 4.0.
- Aircraft data derived from OpenAP (TU Delft), LGPL-3.0.
- Airports: OurAirports, public domain.
- Validation factors: Ryerson et al. 2015, CC BY 3.0.
- Phone charging energy: US EPA, public domain.
- Electricity intensity: European Environment Agency, CC BY 4.0.

The app stores nothing. The flight you enter is sent to Google's Travel Impact Model only
to look it up.
