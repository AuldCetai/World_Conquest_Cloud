"""Reviewed Europe/Middle East plan; reuse the guarded offline authoring writer."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.neutral_ownership_v205 import main as author

SOURCES = {
    'nellenburg': 'https://hls-dhs-dss.ch/de/articles/007066/2007-11-29/',
    'baden': 'https://hls-dhs-dss.ch/de/articles/007392/2018-02-06/',
    'antwerp': 'https://dams1.antwerpen.be/asset/oORWqkDCRmktplXPHNduJ6uH/download-original',
    'sedan': 'https://data.geopf.fr/annexes/gpu/documents/PSMV_08409/354d99f0f44319138aa01e55dd0dcb1d/08409_rapport_20200228.pdf',
    'vas': 'https://szentgotthard.hu/en/history.html',
    'prekmurje': 'https://www.kl-kl.si/files/fb/digitalne_knjige/monografija_lendave/monografija_lendave.pdf',
    'bosnia': 'https://www.fmgg-livno.com/wp-content/uploads/2022/10/CLEUNA_4_za_WEB-2.pdf',
    'urfa': 'https://ekitap.ktb.gov.tr/TR-80983/ms-1098---ms-1922.html',
    'urfa_rulers': 'https://www.sanliurfa.bel.tr/files/1/bsb_sonra/surkav_yayinlari/22_URFA_BOLGESINDE_DEVLET_ADAMLARI_VE_KOMUTANLAR.pdf',
    'jarwanids': 'https://www.cambridge.org/core/journals/international-journal-of-middle-east-studies/article/abs/rival-empires-of-trade-and-imami-shiism-in-eastern-arabia-13001800/F38043232131750B4743A6760FA56EB9',
    'jarwanid_chronology': 'https://www.tandfonline.com/doi/pdf/10.1080/00263206.2024.2449360',
}

GROUPS = [
    ('NELL', 'nellenburg', ['World1400 District 2513'],
     'Nellenburg/Hegau under the counts of Nellenburg before the 1422 Tengen inheritance and 1465 Habsburg purchase. Coarse landgravial jurisdiction; local autonomous lordships are abstracted.'),
    ('AUST', 'baden', ['Province 1401-0073'],
     'Habsburg Baden/Aargau before the Swiss conquest of 1415; do not backdate modern Swiss ownership.'),
    ('BURG', 'antwerp', ['World1400 District 1494'],
     'Antwerp was ceded to Flanders in 1357 and returned to Brabant in 1406. Represent the contemporary Flemish/Burgundian dynastic administration using existing BURG, not a new Brabant state in this cell. Outer rural portions are approximate.'),
    ('FRAN', 'sedan', ['World1400 District 2594'],
     'Sedan/Mouzon district in the French royal sphere after the 1379 attachment. Local seigneurs and ecclesiastical rights remain abstracted; do not backdate the later sovereign principality of Sedan.'),
    ('HUNG', 'vas', ['World1400 District 0791'],
     'Western Vas county/Raba borderland in the Hungarian crown jurisdiction, east of Habsburg Styria. Local noble and abbey rights are abstracted, not an Austrian territorial grant.'),
    ('HUNG', 'prekmurje', ['Province 1401-0193'],
     'Hungarian-crown Prekmurje west of Lendava, with local Banffy and other lordships. Do not assign by modern Slovenia or later Habsburg acquisition.'),
    ('BOSA', 'bosnia', ['World1400 District 1006'],
     'Livno/Glamoc western Bosnian district under the Bosnian crown, with Hrvoje and other local lords. A 1400 royal grant documents Bosnian administration; subordinate lordships are abstracted, not converted to new sovereignty.'),
    ('DOGR', 'urfa', ['Organic189 world_1400 West Asia 076'],
     'Urfa under the local Doger emir Dimashq Khwaja, listed 1399-1404 by the municipal chronology. Timurid submission/raiding is documented, not treated as direct local administration or new subject mechanics. No Aq Qoyunlu conquest before 1404.'),
    ('JARW', 'jarwanids', ['World1400 District 0620'],
     'Jarwanid local authority in the Qatif/al-Ahsa coastal-oasis district around 1400. Conventional dynasty chronology is debated. Hormuz tribute is not equated with direct ownership; no inland Arabian or Qatar maximal claim.'),
]

NEW_TAGS = [
    ('NELL', 'Landgraviate of Nellenburg', 'Nellenburg', 'German', 'Nellenburg',
     'World1400 District 2513', 8.98, 47.84, '#c19f40', 'nellenburg',
     'One existing Hegau/Stockach province represents the landgraviate and overlapping local lordships. Counts of Nellenburg, not their Tengen heirs (1422) or Habsburg purchasers (1465).'),
    ('DOGR', 'Doger emirate of Urfa', 'Urfa', 'Turkmen', 'Urfa',
     'Organic189 world_1400 West Asia 076', 38.79, 37.17, '#aa7962', 'urfa',
     'Local emir Dimashq Khwaja (Dimask Hoca), municipal chronology 1399-1404. Timurid supremacy and later Aq Qoyunlu conquest are distinct from local government. Coarse existing seat district, not all Doger tribal territory.'),
    ('JARW', 'Jarwanid emirate', 'Jarwanids', 'Arabic', 'Al-Ahsa/Qatif district',
     'World1400 District 0620', 49.59, 25.38, '#669589', 'jarwanids',
     'Existing al-Ahsa/Qatif province is a regional seat proxy, not a proven precise court site. Jarwanid dating, rulers and extent vary by source. Local administration and Hormuz tribute are distinguished; no subject-mechanics change.'),
]


if __name__ == '__main__':
    author(release='v206', groups=GROUPS, sources=SOURCES, new_tags=NEW_TAGS,
           scope='Incremental Europe and Middle East neutral ownership; no historical border or existing-owner correction.',
           tag_details={'NELL': {'continent': 'Europe'}, 'DOGR': {'starting_ruler': 'Dimashq Khwaja'}},
           deferred=[
               'Existing owners are not overwritten even when the historical review reveals an issue.',
               'Aquileia/Udine seat is currently Venice-owned; no new patriarchy substituted in a neighbouring neutral cell.',
               'Albanian cells span Venetian, Ottoman and local lordships; defer rather than assign all to one polity.',
               'Northern Scandinavia/Sami lands and remote Russian tributary zones remain neutral; no blanket ethnic or tribute ownership.',
               'Arabian desert interiors remain neutral; no maximal Jarwanid, Hormuz or Rasulid claim.',
               'Nakhchivan/Alinja and other late-Timurid conflict zones need finer chronological separation before assigning.',
               'Modern borders are not used as evidence for circa1400 ownership.'])
