"""World map with each country shaded by its number of authors (a choropleth).

Modelled on the map in the Intelligence Studies Bibliography app: a logarithmic orange
scale so that countries with one author and those with hundreds both stand out, a fixed
Europe-centred frame, exact numbers on hover, and click-a-country to list its publications.
Here the map can also be coloured by World Bank income level.
"""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

COLOURS = ["#fdd0a2", "#fd8d3c", "#d94801", "#7f2704"]   # palest is still clearly orange
INCOME_COLOURS = {
    "High income": "#2E86AB",
    "Upper middle income": "#E84855",
    "Lower middle income": "#F4A261",
    "Low income": "#2A9D8F",
}


def render_country_map(counts, key, colour_by="Author count", height=450):
    """counts: table with 'Country Name', 'Country Code 3', 'Rank', 'Income Level' and
    'Author Count'. Clicking a country stores it in st.session_state[key].
    Returns the rows that couldn't be drawn (e.g. 'No country info')."""
    data = counts[counts["Author Count"] > 0].copy()
    drawable = data["Country Code 3"].astype(str).str.fullmatch(r"[A-Z]{3}")
    on_map, not_on_map = data[drawable].copy(), data[~drawable]
    if on_map.empty:
        st.info("No countries to show on the map.")
        return not_on_map

    on_map["Rank label"] = on_map["Rank"].apply(lambda v: str(int(v)) if pd.notna(v) else "N/A")
    custom = ["Country Name", "Author Count", "Rank label", "Income Level"]
    if colour_by == "Income level":
        fig = px.choropleth(on_map, locations="Country Code 3", color="Income Level",
                            custom_data=custom, color_discrete_map=INCOME_COLOURS,
                            category_orders={"Income Level": list(INCOME_COLOURS)},
                            projection="natural earth")
    else:
        on_map["log_count"] = np.log10(on_map["Author Count"])
        fig = px.choropleth(on_map, locations="Country Code 3", color="log_count",
                            custom_data=custom, color_continuous_scale=COLOURS,
                            projection="natural earth")
        top = max(on_map["Author Count"].max(), 1)
        ticks = [t for t in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000) if t <= top]
        fig.update_layout(coloraxis_colorbar=dict(title="Authors", tickvals=np.log10(ticks),
                                                  ticktext=[str(t) for t in ticks],
                                                  thickness=12, len=0.6))

    fig.update_traces(
        hovertemplate=("<b>%{customdata[0]}</b><br>%{customdata[1]} authors<br>"
                       "Rank %{customdata[2]} · %{customdata[3]}<extra></extra>"),
        marker_line_color="white", marker_line_width=0.5)
    fig.update_geos(showframe=False, showcoastlines=False, showcountries=True, countrycolor="white",
                    showland=True, landcolor="#e5e5e5", showocean=False, showlakes=False,
                    bgcolor="rgba(0,0,0,0)",
                    # Fixed, Europe-centred frame from just above Antarctica to the Arctic
                    projection_rotation=dict(lon=10), lataxis_range=[-57, 84],
                    lonaxis_range=[-170, 190])
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=0, b=0), dragmode=False,
                      paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(title="", orientation="h", y=-0.02, x=0.5, xanchor="center"))
    st.plotly_chart(fig, width="stretch", key=key, on_select="rerun", selection_mode="points",
                    config={"displayModeBar": False})
    return not_on_map


def clicked_country(key):
    """The country clicked on the map with this key, or None."""
    state = st.session_state.get(key) or {}
    points = (state.get("selection") or {}).get("points") or []
    if points and points[0].get("customdata"):
        return points[0]["customdata"][0]
    return None


def country_map_section(df_authorships, df_result, df_final, link_key, final_key, key, item_word):
    """The whole map block: colour switch, map, country table and the list for a clicked country.
    df_authorships links authors to items through link_key; df_final holds one row per item,
    with the same id in final_key."""
    counts = df_authorships["Country Name"].value_counts().reset_index()
    counts.columns = ["Country Name", "Author Count"]
    counts = counts.merge(df_result[["Country Name", "Country Code 3", "Rank", "incomeLevel"]],
                          on="Country Name", how="left").rename(columns={"incomeLevel": "Income Level"})

    st.subheader("Author country affiliations", anchor=False)
    colour_by = st.segmented_control("Colour the map by", ["Author count", "Income level"],
                                     default="Author count", key=f"{key}_colour",
                                     label_visibility="collapsed") or "Author count"
    col1, col2 = st.columns([5, 2])
    with col1:
        not_on_map = render_country_map(counts, key=key, colour_by=colour_by)
        note = f":material/touch_app: Click a country to list its {item_word}."
        missing = not_on_map[not_on_map["Country Name"] != "No country info"]
        if not missing.empty:
            note += " Not on the map: " + ", ".join(
                f"{r['Country Name']} ({r['Author Count']})" for _, r in missing.iterrows()) + "."
        st.caption(note)
    with col2:
        table = counts[["Country Name", "Income Level", "Author Count"]].sort_values(
            "Author Count", ascending=False)
        st.dataframe(table, hide_index=True, width="stretch", height=450)

    picked = clicked_country(key)
    if picked:
        ids = df_authorships.loc[df_authorships["Country Name"] == picked, link_key].unique()
        items = df_final[df_final[final_key].isin(ids)]
        n_authors = df_authorships.loc[df_authorships["Country Name"] == picked, "author_name"].nunique()
        st.markdown(f"##### {picked}: {len(items)} {item_word} with {n_authors} "
                    f"author{'s' if n_authors != 1 else ''} affiliated there")
        return items
    return None
