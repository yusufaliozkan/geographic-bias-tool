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
from openalex_utils import (clean_doi, fetch_work_by_doi, fetch_works_by_id, authorship_rows,
                            fill_missing_countries, load_country_ranks, budget_spent)
from country_map import country_map_section
from share_link import load_shared_search, share_box
from search_reset import reset_button, uploader_key

st.set_page_config(layout = "wide", 
                    page_title='Geographic Bias Tool',
                    page_icon="https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTtoX76TyVQs-o1vEvNuAnYX0zahtSui173gg&s",
                    initial_sidebar_state="auto") 
pd.set_option('display.max_colwidth', None)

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
st.header('Reference affiliation finder', anchor=False)
st.write('''
This tool allows you to identify the author-country affiliations of a selected work's references.
Insert a DOI to find out author country affiliations.
'''
)

st.write('<style>div.row-widget.stRadio > div{flex-direction:row;}</style>', unsafe_allow_html=True)

col1, col2 = st.columns([3,2])
with col1:
    col1, col2 = st.columns(2)
    with col1:
        with st.popover('About this tool', icon=":material/info:"):
        
            st.write('''
            Geographic Bias Tool aims to present data on the diversity of countries and country income level of authors.
            The Reference Finder section finds references of a DOI and country affiliations for the authors of referenced works of that DOI.
            References are found through [OpenAlex](https://openalex.org/) database. **Please note that OpenAlex may not be able to find all references of the work**.
            Countries are ranked based on [World Bank GNI per capita, Atlas method](https://data.worldbank.org/indicator/NY.GNP.PCAP.CD). 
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
                Similarly, OpenAlex may not be able to find all references. For example, one article may have 30 references but you may see that OpenAlex finds only 15 of the references.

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

df_dois = None

st.write('Please insert [DOIs](https://www.doi.org/) (commencing "10.") in separarate rows. Maximum **1 DOI permitted**!')
# Opened from a shared link: fill in its DOI and run the search
load_shared_search('ref_doi_input', 'exclude_profiles')

dois = st.text_input(
    'Type or paste a DOI, then press Enter.', 
    key='ref_doi_input',
    help='DOIs will be without a hyperlink such as 10.1136/bmjgh-2023-013696',
    placeholder=''' e.g.
    10.1136/bmjgh-2023-013696
    '''
    )
# Split the input text into individual DOIs based on newline character
doi_list = dois.split('\n')

# Remove any empty strings that may result from extra newlines
doi_list = [doi.strip() for doi in doi_list if doi.strip()]

# Create a DataFrame
df_dois = pd.DataFrame(doi_list, columns=["doi"])

if df_dois is not None and len(df_dois) > 1:
    st.error('Please enter 1 DOI only!')

else:
    if dois:
        df_dois['doi'] = df_dois['doi'].apply(clean_doi)
        df_dois = df_dois[df_dois['doi'] != ''].drop_duplicates().reset_index(drop=True)
        no_dois = len(df_dois)
        if len(df_dois) > 100:
            st.toast('You entered over 100 DOIs. It may take some time to retrieve results. Please wait.')
        if len(df_dois) >100:
            st.warning('You entered over 100 DOIs. It may take some time to retrieve results.')
        container_info = st.container()

        col1, col2 = st.columns(2)
        with col1:
            with st.container(horizontal=True):
                submit = st.button('Calculate Citation Source Index', icon=":material/search:")
                reset_button(['ref_doi_input', 'exclude_profiles', 'reference_country_map',
                              'reference_country_map_colour'])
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
            with st.status("Finding references and calculating CSI...", expanded=st.session_state.get('status_expanded', True)) as status:
                ## OPENALEX DATA RETRIEVAL
                def fetch_title_and_referenced_works(doi):
                    data = fetch_work_by_doi(doi)
                    if data:
                        referenced_works = [rw.replace("https://openalex.org", "https://api.openalex.org") for rw in data.get('referenced_works') or []]
                        return data.get('id', ''), data.get('title', ''), referenced_works, data.get('referenced_works_count', 0)
                    return None, None, [], 0

                df_dois[['openalex_id', 'title_of_original_work', 'referenced_works', 'referenced_works_count']] = df_dois['doi'].apply(fetch_title_and_referenced_works).apply(pd.Series)

                df_exploded = df_dois.explode('referenced_works')

                if df_exploded['title_of_original_work'].isnull().all():
                    st.error(f'''
                    No record found for **{df_dois['doi'].iloc[0]}** in the [OpenAlex](https://openalex.org/) database! 

                    Make sure that the DOI is correct.

                    If you are sure that the DOI is correct, the OpenAlex database may not be able to find any reference.
                    ''')
                    status.update(label=f"Calculation complete without any results!", state="complete", expanded=True)
                elif df_exploded['referenced_works_count'].iloc[0] == 0:
                    st.error(f'''
                    No reference found for **{df_dois['doi'].iloc[0]}** in the OpenAlex database! Check the record [{df_dois['openalex_id'].iloc[0]}]({df_dois['openalex_id'].iloc[0]})
                    ''')
                    status.update(label=f"Calculation complete without any results!", state="complete", expanded=True)
                else:

                    title_of_work = df_dois['title_of_original_work'].iloc[0] if not df_dois.empty else "No title found"
                    hyperlinked_doi = 'https://doi.org/'+ (df_dois['doi'].iloc[0] if not df_dois.empty else "No DOI found")
                    with container_info:
                        st.info(f'The title of work is **[{title_of_work}]({hyperlinked_doi})**')

                    # All references in batches of 50, in parallel and cached (see openalex_utils.py)
                    status.update(label=f"Fetching {len(df_exploded)} references from OpenAlex...")
                    ref_works = fetch_works_by_id(tuple(df_exploded['referenced_works'].dropna()))
                    authorship_data = []
                    for referenced_work in df_exploded['referenced_works'].dropna():
                        work = ref_works.get(referenced_work.rstrip('/').rsplit('/', 1)[-1])
                        if work:
                            authorship_data.extend(authorship_rows(work, {
                                'referenced_works': referenced_work,
                                'referenced_work_doi': clean_doi(work.get('doi') or ''),
                            }))
                    if not authorship_data:
                        st.error('No author information found for the references of this work in OpenAlex.')
                        status.update(label="Calculation complete without any results!", state="complete", expanded=True)
                        st.stop()
                    df_authorships = pd.DataFrame(authorship_data)
                    if not exclude_author_profile_page:
                        status.update(label="Checking author profiles for missing countries...")
                    df_authorships = fill_missing_countries(df_authorships, exclude_author_profile_page)

                    # Only references OpenAlex returned authors for are analysed
                    df_authorships = pd.merge(df_exploded, df_authorships, on='referenced_works', how='inner')

                    df_result = load_country_ranks()
                    if budget_spent():
                        st.caption(":material/schedule: OpenAlex's free daily allowance for this app is used up, so items were looked up one at a time and this search was slower than usual.")
                    df_authorships = pd.merge(df_authorships, df_result, on='Country Code 2', how='left')

                    df_authorships['author_weighting'] = 1 / df_authorships['author_count']
                    df_authorships['author_weighting_score'] = df_authorships['Rank'] * df_authorships['author_weighting']
                    df_authorships['all_authors'] = df_authorships.groupby('referenced_works')['author_name'].transform(lambda x: ' | '.join(x.astype(str)))

                    # df_authorships['all_authors'] = df_authorships.groupby('referenced_works')['author_name'].transform(lambda x: ' | '.join(x))

                    df_authorships['Country Name'] = df_authorships['Country Name'].fillna('No country info')
                    df_authorships['Rank Label'] = df_authorships['Rank'].apply(lambda v: str(int(v)) if pd.notna(v) else 'N/A')
                    countries_combined = df_authorships.groupby('referenced_works').apply(lambda x: ' | '.join(x['Country Name'].astype(str) + " (" + x['Rank Label'] + ")")).reset_index()
                    countries_combined.columns = ['referenced_works', 'Countries']
                    df_authorships = pd.merge(df_authorships, countries_combined, on='referenced_works', how='left')

                    ## CSI CALCULATION
                    country_count = df_result['Country Code 3'].nunique()

                    df_authorships_mean_rank = df_authorships.groupby('referenced_works')['Rank'].mean()
                    csi = round(df_authorships_mean_rank/country_count, 2)

                    df_authorships = df_authorships.merge(csi.rename('Citation Source Index'), on='referenced_works', how='left')
                    average_rank = df_authorships['Rank'].mean()
                    country_count = df_result['Country Code 3'].nunique()
                    citation_source_index = average_rank / country_count
                    df_final = df_authorships[['Citation Source Index', 'title', 'Countries', 'all_authors', 'author_count', 'referenced_work_doi', 'referenced_works', 'doi']].drop_duplicates().reset_index(drop=True)
                    df_final = df_final.rename(columns={
                        'doi': 'Searched Work DOI',
                        'title': 'Reference Title',
                        'all_authors': 'All Authors',
                        'Countries': 'Countries with Ranks',
                        'author_count':'Author count',
                        'referenced_work_doi':'Reference DOI',
                        'referenced_works':'OpenAlex_ID'
                    })

                    no_authors = df_authorships['author_name'].nunique()
                    no_work = df_final['OpenAlex_ID'].nunique()
                    no_country = df_authorships['Country Code 3'].nunique()
                    
                    st.info(f'**{no_work}** reference(s) found for **{title_of_work}**.')
                    share_box(list(df_dois['doi']), exclude_author_profile_page, 'Reference_finder')
                    @st.fragment
                    def important_note(): 
                        @st.dialog("Important note")
                        def guide(item):
                            st.write('''
                                This tool uses the [OpenAlex](https://openalex.org/) database to find out references and author country affiliation of sources in the references.
                                OpenAlex **may not be able to find all references** for the given work. 
                                For example, the result of 9 references found may not necessarily mean that the research output has 9 references only.
                                Therefore, the results should be verified with checking the research article directly if necessary.
                                ''')
                        if "guide" not in st.session_state:
                            if st.button("Important note", icon=":material/warning:"):
                                guide("Important note")
                        container_refresh_button = st.container()
                    important_note()
                    col1, col2, col3, col4 = st.columns(4)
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
                        st.metric(label=f'Number of references found', value=f'{no_work}')
                    with col4:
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
                            fig = px.bar(country_counts, x='Country Name', y='Count', title='Country Counts')
                            col1.plotly_chart(fig, width="stretch")
                            country_counts = pd.merge(country_counts, df_result, on='Country Name')
                            country_counts = country_counts.drop(columns=['Unnamed: 0', 'Country Code 3', 'Country Code 2', 'name', 'Year','GNI'])
                            columns = ['Country Name', 'Rank', 'incomeLevel', 'Count']
                            country_counts = country_counts[columns]
                            country_counts = country_counts.sort_values(by='Rank', ascending=True).reset_index(drop=True)
                        with col1:
                            income_level_counts = df_authorships['incomeLevel'].value_counts().reset_index()
                            income_level_counts.columns = ['Income Level', 'Count']
                            fig2 = px.pie(income_level_counts, names='Income Level', values='Count', title='Income Level Counts')
                            col2.plotly_chart(fig2, width="stretch")

                        picked_items = country_map_section(
                            df_authorships, df_result, df_final,
                            link_key='referenced_works', final_key='OpenAlex_ID', key='reference_country_map',
                            item_word='references')
                        if picked_items is not None:
                            picked_items = picked_items.assign(**{'Hyperlinked DOI': 'https://doi.org/' + picked_items['Reference DOI'].fillna('')})
                            st.dataframe(
                                picked_items[['Reference Title', 'Countries with Ranks', 'All Authors', 'Citation Source Index', 'Hyperlinked DOI']],
                                column_config={"Hyperlinked DOI": st.column_config.LinkColumn("DOI", display_text="Open article ↗")},
                                hide_index=True, width="stretch")
                    gbi_tool()

                    @st.fragment
                    def display_table():
                        display = st.checkbox('Display publications')
                        if display:
                            df_final['Hyperlinked DOI']='https://doi.org/'+df_final['Reference DOI']

                            df_final
                    display_table()
                    source =   df_authorships['source'].value_counts().reset_index()
                    result_text = ", ".join([f"**{row['count']}** country affiliations found on **{row['source']}**" for index, row in source.iterrows()])
                    if not exclude_author_profile_page:
                        st.write(f'''**Note:** {result_text}. 
                    Country affiliations found on author profile page may not be reliable because author profile pages can contain different author information for similar names.
                    ''')

                    status.update(label=f"Calculation complete! Results found for '{df_authorships['doi'].iloc[0]}'.", state="complete", expanded=True)

    else:
        st.warning("Enter a DOI to calculate the Citation Source Index.")
st.divider()

display_custom_license()