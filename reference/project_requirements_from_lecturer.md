# Course project: Design and development of an urban digital twin

> Converted from [project_requirements_from_lecturer.pdf](project_requirements_from_lecturer.pdf). If something looks off, the PDF is the source of truth.

## Project objective

The objective of the course project is to design and implement a functional digital twin of an urban object, neighbourhood, city, system or process. The digital twin should establish a connection between the physical and digital world, integrate heterogeneous data, represent the state and behaviour of the selected physical asset, and support informed decision-making through visualisation, analysis and/or scenario simulation.

Students should identify a concrete urban challenge and develop a digital twin that addresses clearly defined user needs and measurable objectives. Possible application domains include building energy efficiency, urban mobility, air quality, urban heat islands, public transport, infrastructure maintenance, green infrastructure, waste management and accessibility to public services.

## Project requirements

The project implementation should incorporate the following components:

1. **Problem definition and objectives.** Define the physical asset to be represented, its boundaries, target users and intended purpose. Identify the decisions that the digital twin should support and establish measurable key performance indicators (KPIs) and baseline conditions.
2. **Digital twin architecture.** Design a system architecture that identifies the main software components, their responsibilities, interfaces, and interactions. The architecture should cover data acquisition, integration and storage, digital representation, analytical and/or simulation services, decision support and user interaction. Justify the selection of technologies, frameworks and tools.
3. **Data acquisition and integration.** Integrate at least **three distinct data sources**, such as IoT sensors, open urban datasets, geospatial data, historical records, external APIs, satellite imagery or building information models. Implement appropriate mechanisms for data ingestion, transformation, harmonisation, storage and retrieval. Address data quality, temporal and spatial consistency, and update frequency.
4. **Digital representation and contextualization.** Develop a digital representation of the selected physical asset, including relevant entities, properties, relationships and dynamic states. Where appropriate, incorporate spatial and geometric representations, semantic models and ontologies to establish meaningful relationships between heterogeneous data.
5. **What-if scenario simulation.** Implement functionality that allows users to modify selected parameters, conditions or interventions and investigate their potential impact. Enable comparison between baseline conditions and alternative scenarios using predefined KPIs. Analytical models, rule-based methods, simulation techniques or machine learning may be employed.
6. **Decision recommendation.** Develop a mechanism that generates actionable recommendations based on the current asset state, analytical results or scenario outcomes. Recommendations should be justified by measurable indicators, predefined objectives and relevant constraints, allowing users to understand why a particular action is proposed.
7. **Interactive user interface.** Develop an interactive application that enables users to explore integrated data, monitor asset conditions, configure and execute what-if scenarios, compare results, and examine decision recommendations. Appropriate visualisation techniques may include interactive maps, 2D or 3D representations, dashboards, charts and thematic layers.

The digital twin should incorporate at least one relevant Open Geospatial Consortium (OGC) standard to facilitate interoperability, standardised data access, integration, exchange or visualisation. Depending on the selected use case, students may consider OGC API – Features, SensorThings API, WMS, WFS, GeoPackage, Simple Features, CityGML, 3D Tiles or OGC API – Processes. Students should justify the selection of standards, identify their role within the digital twin architecture and demonstrate their practical application using existing open-source software, libraries or services.

## Expected deliverables

Students should submit a functional digital twin prototype, source code with installation and execution instructions, and technical documentation describing the problem, objectives, architecture, data sources, digital representation, implemented functionalities and evaluation results.

The project should be demonstrated through a presentation and a live demonstration of a representative end-to-end use case.

**The final prototype should demonstrate a complete workflow from real-world data acquisition to informed decision-making, rather than being limited to a static digital model or a visualisation dashboard.**

## Teamwork and project organisation

The course project should be carried out in teams of **3 to 5 students**, following a collaborative software engineering approach. Each team is responsible for the complete digital twin development lifecycle, from requirements analysis and architectural design to implementation, integration, testing and demonstration.

Team members should distribute responsibilities based on their interests and technical competencies, ensuring balanced individual contributions and collective responsibility for the final solution.

**Individual contribution.** The project documentation should clearly identify the responsibilities, the components implemented, and the individual contributions of each team member.

## Evaluation criteria and assessment

The project will be evaluated based on the relevance of the selected problem, the quality of the software architecture, the effectiveness of data integration, the adequacy of the digital representation, the functionality and validity of scenario simulation, the usefulness and explainability of recommendations, the usability of the interactive interface, alignment with OGC standards and the quality of the implementation and documentation.

The final assessment considers both the overall quality of the integrated digital twin and each student's individual contribution. During the final presentation, every team member should demonstrate their contribution and an understanding of the overall architecture, functionality, and interactions among the digital twin components.

## Deadlines

| Deadline | Task | Deliverable |
|---|---|---|
| 03.12.2026 | Team composition and project topic | D1. Wiki entry |
| 10.12.2026 | Problem definition, objectives and requirements | D2. Project scope (1-2 pages) |
| 17.12.2026 | Digital twin architecture and implementation plan | D3. Implementation plan (2-4 pages) |
| 24.01.2027 | Final digital twin prototype, source code, documentation and presentation | D4.1. Source code<br>D4.2. Technical documentation (12-16 pages)<br>D4.3. Presentation, including demo |

## Data sources

1. Sofiaplan, <https://sofiaplan.bg/api/>
2. Sofia Municipality, <https://urbandata.sofia.bg/>
3. NSI, <https://www.nsi.bg/en>
4. Open Meteo, <https://www.nsi.bg/en> (sic: the PDF links this to NSI; Open-Meteo is <https://open-meteo.com/>)
5. Copernicus, <https://dataspace.copernicus.eu/explore-data>
6. OpenStreetMap, <https://www.openstreetmap.org/>
7. Bulgarian ExEA, Air quality, <https://eea.government.bg/kav/>
