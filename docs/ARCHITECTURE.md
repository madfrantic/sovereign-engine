# Sovereign Engine architecture

Streamlit and FastAPI share the local configuration and Python modules in `utils/`. The local store uses SQLite. The review queue records outstanding manual steps and the ledger tracks campaign state. Evidence files are hashed at capture so an operator can compare a later file to its recorded digest.

The broker contact registry is independent of the local tool catalog. The catalog is empty on installation and can be populated by the operator. Site definitions are loaded from local files. Opening a catalog does not import external definitions.
