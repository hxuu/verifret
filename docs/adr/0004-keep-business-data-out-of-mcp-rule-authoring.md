# Keep business data out of MCP rule authoring

The MCP `search_tools` and `execute` tools expose a public schema and one fixed synthetic fixture. Real file paths, field values, organization names, evidence, and outcomes stay in a separate private process. The rule program uses a closed set of typed checks so the private runner can reuse the reviewed program without credentials or a data connection to the MCP server.

The rule program describes how to compare the data. A reviewer binds it to comparable observations and checks each source location inside the private environment. Relative tolerance, arithmetic across several fields, and date ordering run on the original normalized values. A document checksum can identify an unchanged file version if needed for an audit trail.
