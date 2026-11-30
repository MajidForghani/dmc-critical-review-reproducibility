# Initial search templates and observed settings

## Intended Search A

("d-minimal cut" OR "d-minimal cuts" OR "d-minimal-cut" OR "d-minimal-cuts" OR "d-MC" OR "d-MCs") AND ("multistate flow network" OR "multistate flow networks" OR "multi-state flow network" OR "multi-state flow networks" OR "stochastic flow network" OR "stochastic flow networks" OR "multistate network reliability" OR "multi-state network reliability" OR "capacitated-flow network" OR "capacitated-flow networks" OR "capacitated flow network" OR "capacitated flow networks")

## Intended Search B

("maximal capacity vector" OR "maximal capacity vectors" OR "upper boundary vector" OR "upper boundary vectors" OR "upper boundary point" OR "upper boundary points") AND ("multistate flow network" OR "multistate flow networks" OR "multi-state flow network" OR "multi-state flow networks" OR "stochastic flow network" OR "stochastic flow networks" OR "multistate network reliability" OR "multi-state network reliability" OR "capacitated-flow network" OR "capacitated-flow networks" OR "capacitated flow network" OR "capacitated flow networks")

## Observed IEEE Search B

The screenshot shows explicit d-MC terminology AND alternative boundary terminology, rather than alternative boundary terminology AND network terminology. The revised search is reported separately. The screenshot's year endpoints are not sufficient evidence that an explicit date restriction was applied; filter history remains unconfirmed. The same caution applies to the other date sliders.

## Web of Science caveat

The screenshots show Smart Search, semantic-search labels, and a combined-results selection. The first round used Smart Search. The revised round used Topic (TS), and its results are tracked separately.


# Revised search branches used to guide the 27 November database searches

M finds explicit d-MC variants and cut-vector language. B finds upper boundaries and older maximal-vector descriptions. L retrieves older and alternate model names. The broad branches also retrieved studies on binary cuts, probability calculation, simulation, and lower boundaries of success.

### Scopus Advanced Search

M
```
TITLE-ABS-KEY(("d-minimal cut" OR "d-minimal cuts" OR "d-MC" OR "d-MCs" OR "d-mincut" OR "d-mincuts" OR "minimal cut vector" OR "minimal cut vectors" OR "minimal cut" OR "minimal cuts" OR "minimal cutset" OR "minimal cutsets" OR "minimal cut set" OR "minimal cut sets") AND network* AND (multistate OR "multi-state" OR "multi state" OR stochastic OR capacitat* OR "limited flow"))
```

B
```
TITLE-ABS-KEY(("upper boundary" OR "upper-boundary" OR "maximal capacity vector" OR "maximal capacity vectors" OR "maximal and minimal capacity vectors" OR "maximum capacity vector" OR "maximum capacity vectors" OR "maximal state vector" OR "maximal system state" OR "maximum lower vector" OR "maximal lower vector") AND network*)
```

L
```
TITLE-ABS-KEY(("limited-flow network" OR "limited-flow networks" OR "limited flow network" OR "limited flow networks" OR "stochastic distribution network" OR "stochastic distribution networks") AND (reliab* OR unreliab*) AND (cut* OR mincut* OR boundary OR "d-MC" OR "d-MCs"))
```

### Web of Science Core Collection Advanced Search Query Builder

Use the exact Scopus expressions above with `TITLE-ABS-KEY(` replaced by `TS=(`. The parentheses and all inner terms stay the same. The Scopus field covers title, abstract and keywords. WoS Topic also includes Keywords Plus, so the retrieval sets can differ.

### IEEE Xplore Command Search

M1
```
("All Metadata":"d-minimal cut" OR "All Metadata":"d-minimal cuts" OR "All Metadata":"d-MC" OR "All Metadata":"d-MCs" OR "All Metadata":"d-mincut" OR "All Metadata":"d-mincuts") AND "All Metadata":network*
```

M2
```
("All Metadata":"minimal cut" OR "All Metadata":"minimal cuts" OR "All Metadata":"minimal cut vector" OR "All Metadata":"minimal cut vectors" OR "All Metadata":"minimal cutset" OR "All Metadata":"minimal cutsets" OR "All Metadata":"minimal cut set" OR "All Metadata":"minimal cut sets") AND "All Metadata":network* AND ("All Metadata":multistate OR "All Metadata":"multi-state" OR "All Metadata":"multi state" OR "All Metadata":stochastic OR "All Metadata":capacitat* OR "All Metadata":"limited flow")
```

B
```
("All Metadata":"upper boundary" OR "All Metadata":"upper-boundary" OR "All Metadata":"maximal capacity vector" OR "All Metadata":"maximal capacity vectors" OR "All Metadata":"maximal and minimal capacity vectors" OR "All Metadata":"maximum capacity vectors" OR "All Metadata":"maximal state vector" OR "All Metadata":"maximal system state" OR "All Metadata":"maximum lower vector" OR "All Metadata":"maximal lower vector") AND "All Metadata":network*
```

L
```
("All Metadata":"limited-flow network" OR "All Metadata":"limited-flow networks" OR "All Metadata":"limited flow network" OR "All Metadata":"limited flow networks" OR "All Metadata":"stochastic distribution network" OR "All Metadata":"stochastic distribution networks") AND ("All Metadata":reliab* OR "All Metadata":unreliab*) AND ("All Metadata":cut* OR "All Metadata":mincut* OR "All Metadata":boundary OR "All Metadata":"d-MC" OR "All Metadata":"d-MCs")
```

### Syntax sources

- Elsevier Scopus Advanced Search and order of operations. https://www.elsevier.support/scopus/answer/how-can-i-best-use-the-advanced-search
- Clarivate field tags, Smart Search and source-item coverage. https://webofscience.zendesk.com/hc/en-us/articles/26916347018257-Web-of-Science-Core-Collection-Advanced-Search-Field-Tags · https://webofscience.zendesk.com/hc/en-us/articles/32587676013713-Smart-Search · https://support.clarivate.com/ScientificandAcademicResearch/s/article/Web-of-Science-Core-Collection-Definition-of-Source-Items?language=en_US
- IEEE search engine syntax and field names. https://ieeexplore.ieee.org/Xplorehelp/searching-ieee-xplore/search-engine
- Hao et al. IEEE record and Sharma's journal coverage statement. https://ieeexplore.ieee.org/document/8472155/ · https://link.springer.com/journal/41870


The project exports give the realized record counts. These strings are the documented query templates. Some original interface settings and processed queries were only partially captured. The 19 November results remain in the retrieval index with separate file provenance.
