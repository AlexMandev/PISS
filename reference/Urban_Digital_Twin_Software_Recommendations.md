# Open-source software for urban digital twin projects

> Converted from [Urban_Digital_Twin_Software_Recommendations.pdf](Urban_Digital_Twin_Software_Recommendations.pdf). If something looks off, the PDF is the source of truth.

Digital Twin Module | Bachelor’s programme in Software Engineering

Select a manageable set of interoperable technologies appropriate to the use case, data availability and team experience. The software names link directly to project websites or repositories.

## 1. Architecture and system design

|**Software**|**Purpose**|
|---|---|
|[Eclipse Ditto](https://eclipse.dev/ditto/)|Digital twin management, state synchronisation, and device integration.|
|[FIWARE](https://www.fiware.org/)|Context information management and smart-city applications.|
|[FROST Server](https://github.com/FraunhoferIOSB/FROST-Server)|Sensor observations using OGC SensorThings API.|
|[Draw.io](https://www.drawio.com/)|Architecture, component and data-flow diagrams.|
|[PlantUML](https://plantuml.com/)|UML component, deployment, class and sequence diagrams.|
|[Docker Engine](https://github.com/moby/moby)|Containerization and deployment.|
|[FastAPI](https://fastapi.tiangolo.com/)|REST APIs and service integration.|
|[Spring Boot](https://spring.io/projects/spring-boot)|Java backend services and microservices.|

## 2. Data acquisition and integration

|**Software**|**Purpose**|
|---|---|
|[Node-RED](https://nodered.org/)|Visual data acquisition and integration workflows.|
|[Apache NiFi](https://nifi.apache.org/)|Automated ingestion, transformation and routing.|
|[Eclipse Mosquitto](https://mosquitto.org/)|MQTT messaging and IoT communication.|
|[Apache Kafka](https://kafka.apache.org/)|Real-time event streaming.|
|[Apache Airflow](https://airflow.apache.org/)|Scheduling and orchestration of data workflows.|
|[Pandas](https://pandas.pydata.org/)|Cleaning and integration of structured datasets.|
|[GeoPandas](https://geopandas.org/)|Geospatial data processing and integration.|
|[GDAL](https://gdal.org/)|Raster and vector data conversion.|
|[Apache Spark](https://spark.apache.org/)|Large-scale processing and streaming analytics.|
|[Great Expectations](https://greatexpectations.io/)|Data quality assessment and validation.|
|[OpenRefine](https://openrefine.org/)|Data cleaning and reconciliation.|

## 3. Data storage and management

|**Software**|**Purpose**|
|---|---|
|[PostgreSQL](https://www.postgresql.org/)|Relational data storage and queries.|
|[PostGIS](https://postgis.net/)|Spatial storage, queries and analysis.|
|[InfluxDB OSS](https://www.influxdata.com/)|Time-series sensor observations.|
|[Apache IoTDB](https://iotdb.apache.org/)|IoT time-series database.|
|[Apache CouchDB](https://couchdb.apache.org/)|Semi-structured JSON documents.|
|[DuckDB](https://duckdb.org/)|Lightweight analytical database for CSV, JSON and Parquet.|
|[Apache Jena](https://jena.apache.org/)|RDF storage, semantic queries and reasoning.|
|[Eclipse RDF4J](https://rdf4j.org/)|RDF knowledge graph storage and queries.|

## 4. Digital representation and contextualization

|**Software**|**Purpose**|
|---|---|
|[QGIS](https://qgis.org/)|Geospatial modelling, editing and analysis.|
|[3DCityDB](https://www.3dcitydb.org/)|Semantic 3D city models based on CityGML.|
|[Blender](https://www.blender.org/)|3D geometric modelling.|
|[FreeCAD](https://www.freecad.org/)|Parametric modelling of physical objects.|
|[IfcOpenShell](https://ifcopenshell.org/)|Processing IFC building information models.|
|[Bonsai](https://bonsaibim.org/)|BIM authoring and semantic building modelling.|
|[Protégé](https://protege.stanford.edu/)|Ontology and semantic information modelling.|
|[RDFLib](https://rdflib.readthedocs.io/)|RDF knowledge graph manipulation and queries in Python.|
|[Eclipse BaSyx](https://eclipse.dev/basyx/)|Asset Administration Shell representations.|
|[PyProj](https://pyproj4.github.io/pyproj/)|Coordinate reference systems and transformations.|
|[Shapely](https://shapely.readthedocs.io/)|Geometric modelling and spatial operations.|

## 5. What-if simulation: general-purpose tools

|**Software**|**Purpose**|
|---|---|
|[SimPy](https://simpy.readthedocs.io/)|Discrete-event simulation.|
|[Mesa](https://mesa.readthedocs.io/)|Agent-based modelling.|
|[SciPy](https://scipy.org/)|Numerical modelling and optimization.|
|[OpenModelica](https://openmodelica.org/)|Dynamic physical system simulation.|
|[NetworkX](https://networkx.org/)|Graph-based modelling of urban networks.|
|[OSMnx](https://osmnx.readthedocs.io/)|Urban street network acquisition and analysis.|
|[scikit-learn](https://scikit-learn.org/)|Predictive modelling, regression and classification.|
|[PyTorch](https://pytorch.org/)|Machine learning and deep learning.|

## 5.1 Domain-specific simulation

|**Software**|**Purpose**|
|---|---|
|[SUMO](https://eclipse.dev/sumo/)|Urban traffic: street closure scenarios.|
|[MATSim](https://www.matsim.org/)|Mobility: changes in public transport frequency.|
|[EnergyPlus](https://energyplus.net/)|Building energy: modified heating schedules.|
|[OpenStudio](https://openstudio.net/)|Building energy: improved insulation.|
|[City Energy Analyst](https://www.cityenergyanalyst.com/)|District energy: photovoltaic installation.|
|[PyPSA](https://pypsa.org/)|Energy systems: increased renewable capacity.|
|[pgRouting](https://pgrouting.org/)|Accessibility: new pedestrian connections.|

## 6. Decision recommendation and optimization

|**Software**|**Purpose**|
|---|---|
|[Google OR-Tools](https://developers.google.com/optimization)|Routing, allocation and scheduling optimization.|
|[Pyomo](https://www.pyomo.org/)|Mathematical optimization under constraints.|
|[PuLP](https://coin-or.github.io/pulp/)|Linear and mixed-integer optimization.|
|[pymoo](https://pymoo.org/)|Multi-objective optimization and trade-offs.|
|[scikit-criteria](https://scikit-criteria.quatrope.org/)|Multi-criteria decision analysis and ranking.|
|[Drools](https://www.drools.org/)|Rule-based reasoning and recommendations.|
|[OWL-RL](https://github.com/RDFLib/OWL-RL)|Semantic reasoning over RDF graphs.|
|[SHAP](https://shap.readthedocs.io/)|Explanation of machine learning predictions.|
|[LangChain](https://www.langchain.com/)|Conversational decision-support applications.|
|[Ollama](https://ollama.com/)|Local language model execution and recommendation explanations.|

## 7. Interactive interfaces and dashboards

|**Software**|**Purpose**|
|---|---|
|[Streamlit](https://streamlit.io/)|Interactive Python applications.|
|[Plotly Dash](https://dash.plotly.com/)|Analytical dashboards and scenario exploration.|
|[Grafana OSS](https://grafana.com/oss/grafana/)|Real-time monitoring and time-series visualization.|
|[Apache Superset](https://superset.apache.org/)|Dashboards and exploratory analysis.|
|[ThingsBoard Community Edition](https://thingsboard.io/)|IoT dashboards and rule-based processing.|
|[Apache ECharts](https://echarts.apache.org/)|Interactive charts and multidimensional visualization.|
|[React](https://react.dev/)|Interactive web applications.|
|[Vue.js](https://vuejs.org/)|Component-based web interfaces.|

## 7.1 Spatial and 3D visualization

|**Software**|**Purpose**|
|---|---|
|[Leaflet](https://leafletjs.com/)|Interactive 2D maps and thematic layers.|
|[OpenLayers](https://openlayers.org/)|Advanced web geospatial visualization.|
|[MapLibre GL JS](https://maplibre.org/)|Vector maps and 3D buildings.|
|[CesiumJS](https://cesium.com/platform/cesiumjs/)|3D geospatial visualization and 3D Tiles.|
|[Three.js](https://threejs.org/)|Browser-based interactive 3D scenes.|
|[deck.gl](https://deck.gl/)|Large-scale geospatial visualization.|
|[Potree](https://potree.org/)|Web visualization of large point clouds.|
|[GeoServer](https://geoserver.org/)|Standardized geospatial web services.|
|[pydeck](https://deckgl.readthedocs.io/)|Python-based interactive geospatial visualization.|

## 8. Development, testing and deployment

|**Software**|**Purpose**|
|---|---|
|[Git](https://git-scm.com/)|Source code version control.|
|[JupyterLab](https://jupyter.org/)|Data exploration and model development.|
|[VSCodium](https://vscodium.com/)|Integrated development environment.|
|[pytest](https://docs.pytest.org/)|Automated Python testing.|
|[JUnit](https://junit.org/)|Automated Java testing.|
|[MLflow](https://mlflow.org/)|Machine learning experiment tracking.|
|[Docker Compose](https://github.com/docker/compose)|Multi-component application deployment.|
|[Keycloak](https://www.keycloak.org/)|Authentication and access control.|

## Example technology stack

Data acquisition: Node-RED, Pandas, GeoPandas. Storage and representation: PostgreSQL, PostGIS, RDFLib. Simulation: SciPy, scikit-learn, SimPy. Recommendations: OR-Tools, scikit-criteria or decision rules. Interface: Streamlit, Plotly, pydeck. FastAPI can connect analytical services to the interface.

## Example stacks by project topic

|**Use case**|**Data and storage**|**Simulation and decisions**|**Interface**|
|---|---|---|---|
|Building energy|Node-RED, Pandas, InfluxDB|EnergyPlus, SciPy, Pyomo|Streamlit, Plotly|
|Urban mobility|OSMnx, GeoPandas, PostGIS|SUMO, NetworkX, OR-Tools|Streamlit, MapLibre|
|Urban heat island|GDAL, GeoPandas, PostGIS|scikit-learn, SciPy, pymoo|Streamlit, pydeck|
|Air quality|Node-RED, Pandas, PostGIS|scikit-learn, SciPy, scikit-criteria|Streamlit, Plotly|
|Accessibility|OSMnx, GeoPandas, PostGIS|NetworkX, pgRouting, OR-Tools|Leaflet, Streamlit|
|Smart parking|Mosquitto, Node-RED, PostgreSQL|SimPy, scikit-learn, OR-Tools|Dash, Leaflet|
|3D neighbourhood|IfcOpenShell, 3DCityDB, PostGIS|Python models, pymoo|CesiumJS, FastAPI|
|Maintenance|Mosquitto, Pandas, InfluxDB|scikit-learn, Drools, SHAP|Grafana, Streamlit|
|Waste management|Node-RED, GeoPandas, PostGIS|SimPy, OR-Tools|Streamlit, Leaflet|
