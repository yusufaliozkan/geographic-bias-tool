import streamlit as st
import pandas as pd
import requests
import xml.etree.ElementTree as ET
import streamlit.components.v1 as components
import xml.etree.ElementTree as ET
import matplotlib.pyplot as plt
import plotly.express as px
from copyright import display_custom_license
import numpy as np
import plotly.express as px
import time
from sidebar_content import sidebar_content
from openalex_utils import (clean_doi, fetch_works_by_doi, authorship_rows,
                            fill_missing_countries, load_country_ranks, budget_spent)
from country_map import country_map_section
from share_link import load_shared_search, share_box
from search_reset import reset_button, uploader_key

st.set_page_config(layout = "wide", 
                    page_title='Geographic Bias Tool',
                    page_icon="https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTtoX76TyVQs-o1vEvNuAnYX0zahtSui173gg&s",
                    initial_sidebar_state="auto") 
pd.set_option('display.max_colwidth', None)

# home_page = st.Page('Home.py', title='Affiliation finder')
# reference_finder = st.Page('Reference_finder.py', title='Reference finder')
# reference_finder2 = st.Page('Reference_finder copy.py', title='Reference finder2')

# pg = st.navigation([home_page, reference_finder, reference_finder2])

# pg.run()

sidebar_content() 

st.markdown(
    """
    <a href="https://www.imperial.ac.uk">
        <img src="https://upload.wikimedia.org/wikipedia/commons/0/06/Imperial_College_London_new_logo.png" width="300">
    </a>
    """,
    unsafe_allow_html=True
)
st.title('Geographic Bias Tool', anchor=False)

st.header('Publication affiliation finder')
st.write('''
This tool helps you identify the author-country affiliations of publications. 
Get your DOIs ready and find the affiliations and the Citation Source Index.
''')

st.write('<style>div.row-widget.stRadio > div{flex-direction:row;}</style>', unsafe_allow_html=True)

col1, col2 = st.columns([3,2])
with col1:
    col1, col2 = st.columns(2)
    with col1:
        with st.popover('About this tool', icon=":material/info:"):
    
            st.write('''
            Geographic Bias Tool aims to present data on the diversity of countries and country income level of authors. 
            You can submit DOIs of publications to see the authors' country affiliations and country income statuses. 
            The tool aims to identify authors of given DOIs and found their country affiliations. Countries are ranked based on [World Bank GNI per capita, Atlas method](https://data.worldbank.org/indicator/NY.GNP.PCAP.CD). 
            The Citation Source Index is calculated to show the geographic bias of the given publication set.
            '''
            )
            with st.expander('Who developed the Geographic Bias Tool?'):
                st.write('''
                Geographic Bias Tool has been developed by [Imperial College London](https://www.imperial.ac.uk/admin-services/library/learning-support/geo-bias/).
                It was first developed to understand the geographical diversity of publications in Imperial reading lists. 
                Another version of the same tool is available on a Power BI dashboard for Imperial staff and students only.                
                ''')
            with st.expander('What is the Citation Source Index (CSI)?'):
                st.write('''
                Citation Source Index (CSI) is a weighted average of the World Bank rankings for Gross National Income (GNI) per capita of the countries where the authors in that citation are from. 

                The CSI ranges from 0 to 1, so a CSI closer to 1 means the overall development index of the countries represented by the authors that published the article is high or vice versa. 
                If the authors on an article were all from Afghanistan then the CSI would be 0.01. 
                If the authors on an article were all from the UK then the CSI would be 0.88. 
                The CSI for the reading list as a whole is the average of all the CSI scores for the readings provided on that list and that are available for analysis through this platform.

                For more information, the following article: https://link.springer.com/article/10.1007/s11192-021-04231-3
                '''
                )
            with st.expander('Where does the data come from?'):
                st.write('''
                Publications data (title, author name(s), country affiliations) are retrieved through [OpenAlex API](https://docs.openalex.org/how-to-use-the-api/api-overview).

                Countries are ranked by using [World Bank GNI per capita, Atlas method](https://data.worldbank.org/indicator/NY.GNP.PCAP.CD).

                Country income statuses are retrieved from [World Bank API](https://api.worldbank.org/v2/country/?per_page=1000).
                '''
                )
            with st.expander('Limitations and caveats of the tool'):
                st.write(f'''
                * The tool searches author affiliations with DOIs. Items without a DOI will be excluded from the search. 
                Some output types (such as journal articles) are usually assigned more DOIs than other types. 
                So, for instance, you may not be able to find author affiliations for books or book chapters.

                * This tool identifies affiliations from the [OpenAlex database](https://openalex.org/).
                OpenAlex may not be able to identify all DOIs or author affiliations for various reasons. 

                * Where the affiliation information is not available for an author on the article page, the tool goes to the author's profile page on OpenAlex and checks the affiliation from there.
                This may not always give the best result as similar names can be listed under the same author profile page. 
                Check the note section at the bottom after performing your search.

                * The World Bank's GNI per capita ranking is considered as a robust indicator of country income level. However, there are some caveats on the data. 
                The classification terms can be arbitraty or outdated.

                * Citation Source Index (CSI) and this tool should not be used to compare research outputs or the datasets. 
                Having a low or high CSI does not signify the quality of individual paper or a set of outputs.
                The tool should be used to understand the nature of sources from the affiliation point of view.

                * Bear in mind that this tool does not show authors' country of origin or background but shows the affiliated country where the author wrote the paper.
                For instance, the author affiliation of the United Kingdom doesn't necessarily mean that the author is originally from the United Kingdom.  

                * The country information is sourced from OpenAlex and may be adjusted to align with the country names used by the World Bank to generate the CSI. 
                As a result, certain country names and disputed territories might be displayed differently or not be displayed in this tool. 
                The creator of this tool assumes no responsibility for any omissions or inaccuracies.
                '''
                )
            with st.expander('Reading list about the project'):
                st.caption(f'''
                Harris, Matthew. *Decolonizing Healthcare Innovation: Low-Cost Solutions from Low-Income Countries*. Routledge, 2024, https://www.routledge.com/Decolonizing-Healthcare-Innovation-Low-Cost-Solutions-from-Low-Income-Countries/Harris/p/book/9781032284958.

                Harris, Matthew, Joachim Marti, et al. ‘Explicit Bias Toward High-Income-Country Research: A Randomized, Blinded, Crossover Experiment Of English Clinicians’. *Health Affairs*, vol. 36, no. 11, Nov. 2017, pp. 1997–2004. DOI.org (Crossref), https://doi.org/10.1377/hlthaff.2017.0773.

                Harris, Matthew, James Macinko, et al. ‘Measuring the Bias against Low-Income Country Research: An Implicit Association Test’. *Globalization and Health*, vol. 13, no. 1, Nov. 2017, p. 80. BioMed Central, https://doi.org/10.1186/s12992-017-0304-y.

                Pan, Raj Kumar, et al. ‘World Citation and Collaboration Networks: Uncovering the Role of Geography in Science’. *Scientific Reports*, vol. 2, no. 1, Nov. 2012, p. 902. www.nature.com, https://doi.org/10.1038/srep00902.

                Price, Robyn, et al. ‘A Novel Data Solution to Inform Curriculum Decolonisation: The Case of the Imperial College London Masters of Public Health’. *Scientometrics*, vol. 127, no. 2, Feb. 2022, pp. 1021–37. Springer Link, https://doi.org/10.1007/s11192-021-04231-3.

                Skopec, Mark, et al. ‘Decolonization in a higher education STEMM institution – is “epistemic fragility” a barrier?’ *London Review of Education*, vol. 19, no. 1, June 2021. journals.uclpress.co.uk, https://doi.org/10.14324/LRE.19.1.18.

                ''')
    with col2:
        if st.button(
            "Home", 
            help='Go to Home page',
            icon=":material/home:"
            ):
            st.switch_page("home/Home.py")
st.divider()

st.markdown("""
    <style>
    [data-testid="stMetricValue"] {
        font-size: 2rem;
        color: #E87722;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.9rem;
        color: #555;
    }
    </style>
""", unsafe_allow_html=True)

df_dois = None

# Opened from a shared link: fill in its DOIs and run the search
load_shared_search('doi_input', 'exclude_profiles', extra_state={'input_mode': 'Insert DOIs'})

radio = st.radio('Select an option', ['Insert DOIs', 'Upload a file with DOIs'], key='input_mode')
if radio == 'Insert DOIs':
    st.write('Please insert [DOIs](https://www.doi.org/) (commencing "10.") in separarate rows. Maximum **500 DOIs permitted**!')
    dois = st.text_area(
        'Type or paste in one DOI per line in this box, then press Ctrl+Enter.', 
        key='doi_input',
        help='DOIs will be without a hyperlink such as 10.1136/bmjgh-2023-013696',
        placeholder=''' e.g.
        10.1136/bmjgh-2023-013696
        10.1097/jac.0b013e31822cbdfd
        '''
        )
    # Split the input text into individual DOIs based on newline character
    doi_list = dois.split('\n')
    
    # Remove any empty strings that may result from extra newlines
    doi_list = [doi.strip() for doi in doi_list if doi.strip()]
    
    # Create a DataFrame
    df_dois = pd.DataFrame(doi_list, columns=["doi"])
else:
    st.write('Please upload and submit a .csv file of [DOIs](https://www.doi.org/) (commencing “10.") in separate rows. **Maximum 500 DOIs permitted**!')
    st.warning('The title of the column containing DOIs should be one of the followings: doi, DOI, dois, DOIs, Hyperlinked DOI. Otherwise the tool will not identify DOIs.')
    dois = st.file_uploader("Choose a CSV file", type="csv", key=uploader_key('doi_file'))

    if dois is not None:
        # Read the uploaded CSV file into a DataFrame
        df = pd.read_csv(dois)
        
        # List of possible DOI column names
        doi_columns = ['doi', 'DOI', 'dois', 'DOIs', 'Hyperlinked DOI']
        
        # Find the first matching DOI column
        doi_column = None
        for col in doi_columns:
            if col in df.columns:
                doi_column = col
                break
        
        if doi_column:
            # Create a DataFrame with DOIs only
            df_dois = df[[doi_column]]
            df_dois.columns = ['doi']  # Standardize column name to 'DOI'
        
        else:
            st.error('''
            No DOI column in the file.
            
            Make sure that the column listing DOIs have one of the following alternative names:
            'doi', 'DOI', 'dois', 'DOIs', 'Hyperlinked DOI'
            ''')
            st.stop()
    else:
        st.write("Please upload a CSV file to calculate CSI.")

if df_dois is not None and len(df_dois) > 500:
    st.error('Please enter 500 or fewer DOIs')

else:
    if dois:
        df_dois['doi'] = df_dois['doi'].apply(clean_doi)
        df_dois = df_dois[df_dois['doi'] != ''].drop_duplicates().reset_index(drop=True)
        no_dois = len(df_dois)
        if len(df_dois) > 100:
            st.toast('You entered over 100 DOIs. It may take some time to retrieve results. Please wait.')
        if len(df_dois) >100:
            st.warning('You entered over 100 DOIs. It may take some time to retrieve results.')
        st.info(f'You entered {no_dois} unique DOIs')
        with st.expander(f'See the DOIs you entered'):
            df_dois

        col1, col2 = st.columns(2)
        with col1:
            with st.container(horizontal=True):
                submit = st.button('Calculate Citation Source Index', icon=":material/search:")
                reset_button(['doi_input', 'exclude_profiles', 'affiliation_country_map',
                              'affiliation_country_map_colour'])
        with col2:
            exclude_author_profile_page = st.checkbox(
                'Do not show affiliations from the author profile page',
                key='exclude_profiles',
                help='''
                Author affiliation may not always be present on the article page. 
                In that case, the tool will go to the author profile and try to identify author affiliation from there.
                However, country affiliations found on author profile pages may not be reliable because author profile pages can contain different author information for similar names.
                '''
                )

        if submit or st.session_state.get('status_expanded', False):

            if submit:
                st.session_state['status_expanded'] = True
            with st.status("Finding sources and calculating CSI...", expanded=st.session_state.get('status_expanded', True)) as status:
                ## OPENALEX DATA RETRIEVAL: batched, parallel and cached (see openalex_utils.py)
                status.update(label=f"Fetching {no_dois} DOIs from OpenAlex...")
                works = fetch_works_by_doi(tuple(df_dois['doi']))
                authorship_data = []
                for doi in df_dois['doi']:
                    work = works.get(doi)
                    if work:
                        authorship_data.extend(authorship_rows(work, {'doi': doi}))
                df_authorships = pd.DataFrame(authorship_data)
                openalex_found_dois = len(df_authorships)
                if openalex_found_dois == 0:
                    st.error('''
                    No DOIs found! 

                    Check your DOIs and submit them again. 

                    If you are sure that the DOIs are correct, they may not be available in the [OpenAlex](https://openalex.org/) database.
                    ''')
                    status.update(label=f"Calculation complete without any results!", state="complete", expanded=True)
                else:
                    if not exclude_author_profile_page:
                        status.update(label="Checking author profiles for missing countries...")
                    df_authorships = fill_missing_countries(df_authorships, exclude_author_profile_page)
                    df_result = load_country_ranks()
                    if budget_spent():
                        st.caption(":material/schedule: OpenAlex's free daily allowance for this app is used up, so items were looked up one at a time and this search was slower than usual.")
                    df_authorships = pd.merge(df_authorships, df_result, on='Country Code 2', how='left')


                    df_authorships['Country Name'] = df_authorships['Country Name'].fillna('No country info')
                    df_authorships['Rank'] = pd.to_numeric(df_authorships['Rank'], errors='coerce')
                    df_authorships['Rank Label'] = df_authorships['Rank'].apply(
                        lambda v: str(int(v)) if pd.notna(v) else 'N/A'
                    )
                    df_authorships['all_authors'] = df_authorships.groupby('doi')['author_name'].transform(lambda x: ' | '.join(x))
                    countries_combined = (
                        df_authorships.groupby('doi')
                        .apply(lambda x: ' | '.join(
                            x['Country Name'].astype(str) + " (" + x['Rank Label'] + ")"
                        ))
                        .reset_index(name='Countries')
                    )

                    df_authorships = pd.merge(df_authorships, countries_combined, on='doi', how='left')


                    ## CSI CALCULATION
                    country_count = df_result['Country Code 3'].nunique()

                    df_authorships_mean_rank = df_authorships.groupby('doi')['Rank'].mean()
                    csi = round(df_authorships_mean_rank/country_count, 2)

                    df_authorships = df_authorships.merge(csi.rename('Citation Source Index'), on='doi', how='left')
                    average_rank = df_authorships['Rank'].mean()
                    country_count = df_result['Country Code 3'].nunique()
                    citation_source_index = average_rank / country_count
                    df_final = df_authorships[['Citation Source Index', 'doi', 'title', 'Countries', 'all_authors', 'author_count']].drop_duplicates().reset_index(drop=True)
                    df_final = df_final.rename(columns={
                        'doi': 'DOI',
                        'title': 'Title',
                        'all_authors': 'All Authors',
                        'Countries': 'Countries with Ranks',
                        'author_count':'Author count'
                    })

                    csv = df_final.to_csv(index=False).encode('utf-8')
                    st.download_button(
                        label="Download results as CSV",
                        data=csv,
                        file_name='affiliation_results.csv',
                        mime='text/csv',
                        icon=":material/download:"
                    )

                    no_authors = df_authorships['author_name'].nunique()
                    no_doi_found = df_final['DOI'].nunique()
                    no_country = df_authorships['Country Code 3'].nunique()

                    st.info(f'Results found for {no_doi_found} DOIs out of {no_dois}')
                    share_box(list(df_dois['doi']), exclude_author_profile_page, 'Affiliation_finder')
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric(
                            label=f'Citation Source Index', 
                            value=f'{round(citation_source_index, 2)}',
                            help='''
                            Citation Source Index (CSI) is a weighted average of the World Bank rankings for Gross National Income (GNI) per capita of the countries where the authors in that citation are from. 
                            ''')
                    with col2:
                        st.metric(label=f'Number of unique authors', value=f'{no_authors}')
                    with col3:
                        st.metric(label=f'Number of unique author countries', value=f'{no_country}')

                    col1, col2 = st.columns([3,2])
                    with col1:
                        country_counts = df_authorships['Country Name'].value_counts().reset_index()
                        country_counts.columns = ['Country Name', 'Count']
                        country_counts = pd.merge(country_counts, df_result, on='Country Name')
                        country_counts = country_counts.drop(columns=['Unnamed: 0', 'Country Code 3', 'Country Code 2', 'name', 'Year','GNI'])
                        columns = ['Country Name', 'Rank', 'incomeLevel', 'Count']
                        country_counts = country_counts[columns]
                        new_column_names = {
                            'incomeLevel': 'Income Level',
                            'Count': 'Author Count',
                        }
                        country_counts = country_counts.rename(columns=new_column_names)
                        country_counts = country_counts.sort_values(by='Rank', ascending=True).reset_index(drop=True)
                        st.markdown(
                            '##### Author country affiliations, country ranks, and income statuses',
                            help='Countries are ranked in reverse order, with wealthier countries having lower ranks. For instance, the UK is ranked 180. This inverse ranking is intentional for calculating the CSI.'
                        )
                        country_counts
                    with col2:
                        if not np.isnan(citation_source_index):
                            fig3 = px.box(df_final, y= 'Citation Source Index', title='Box Plot of Citation Source Index')
                            col2.plotly_chart(fig3, width="stretch") 

                    @st.fragment
                    def gbi_tool():
                        col1, col2 = st.columns([3,2])
                        with col1:
                            country_counts = df_authorships['Country Name'].value_counts().reset_index()
                            country_counts.columns = ['Country Name', 'Count']
                            fig = px.bar(
                                country_counts,
                                x='Country Name',
                                y='Count',
                                title='Author Countries',
                                color='Count',
                                color_continuous_scale='Oranges',
                                template='plotly_white'
                            )
                            fig.update_layout(
                                xaxis_title='',
                                yaxis_title='Number of Authors',
                                coloraxis_showscale=False,
                                title_font_size=16
                            )
                            fig.update_xaxes(tickangle=-45)
                            col1.plotly_chart(fig, width="stretch")
                            country_counts = pd.merge(country_counts, df_result, on='Country Name')
                            country_counts = country_counts.drop(columns=['Unnamed: 0', 'Country Code 3', 'Country Code 2', 'name', 'Year','GNI'])
                            columns = ['Country Name', 'Rank', 'incomeLevel', 'Count']
                            country_counts = country_counts[columns]
                            country_counts = country_counts.sort_values(by='Rank', ascending=True).reset_index(drop=True)
                        with col1:
                            income_level_counts = df_authorships['incomeLevel'].value_counts().reset_index()
                            income_level_counts.columns = ['Income Level', 'Count']
                            fig2 = px.pie(
                                income_level_counts,
                                names='Income Level',
                                values='Count',
                                title='Author Income Levels',
                                hole=0.4,
                                color_discrete_sequence=[
                                    '#2E86AB',  # blue - High income
                                    '#E84855',  # red - Upper middle income
                                    '#F4A261',  # orange - Lower middle income
                                    '#2A9D8F',  # teal - Low income
                                    '#AAAAAA',  # grey - No country info
                                ],
                                template='plotly_white'
                            )
                            fig2.update_traces(textposition='outside', textinfo='percent+label')
                            fig2.update_layout(showlegend=False)
                            col2.plotly_chart(fig2, width="stretch")

                        st.markdown("##### Authors by income level")
                        income_summary = df_authorships.groupby('incomeLevel')['author_name'].nunique().reset_index()
                        income_summary.columns = ['Income Level', 'Unique Authors']
                        for col, (_, row) in zip(st.columns(max(len(income_summary), 1)), income_summary.iterrows()):
                            col.metric(label=row['Income Level'], value=row['Unique Authors'])

                        picked_items = country_map_section(
                            df_authorships, df_result, df_final,
                            link_key='doi', final_key='DOI', key='affiliation_country_map',
                            item_word='publications')
                        if picked_items is not None:
                            picked_items = picked_items.assign(**{'Hyperlinked DOI': 'https://doi.org/' + picked_items['DOI']})
                            st.dataframe(
                                picked_items[['Title', 'Countries with Ranks', 'All Authors', 'Citation Source Index', 'Hyperlinked DOI']],
                                column_config={"Hyperlinked DOI": st.column_config.LinkColumn("DOI", display_text="Open article ↗")},
                                hide_index=True, width="stretch")
                            
                    gbi_tool()
 
                    @st.fragment
                    def display_table():
                        display = st.checkbox('Display publications')
                        if display:
                            df_final['Hyperlinked DOI'] = 'https://doi.org/' + df_final['DOI']
                            st.data_editor(
                                df_final,
                                column_config={
                                    "Hyperlinked DOI": st.column_config.LinkColumn(
                                        "Hyperlinked DOI",
                                        help="Click to open the publication",
                                        display_text="Open article ↗",
                                        disabled=True
                                    )
                                },
                                hide_index=True,
                                disabled=True
                            )
                    display_table()
                    source =   df_authorships['source'].value_counts().reset_index()
                    result_text = ", ".join([f"**{row['count']}** country affiliations found on **{row['source']}**" for index, row in source.iterrows()])
                    if not exclude_author_profile_page:
                        st.write(f'''**Note:** {result_text}. 
                    Country affiliations found on author profile page may not be reliable because author profile pages can contain different author information for similar names.
                    ''')

                    status.update(label=f"Calculation complete! Results found for {no_doi_found} DOIs", state="complete", expanded=True)
    else:
        st.warning("Enter DOIs in the text area or upload a file to calculate the Citation Source Index.")

st.divider()

display_custom_license()