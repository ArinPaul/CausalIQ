"""Check graphical identification from observed variable names alone."""

import networkx as nx
import pandas as pd
from dowhy import CausalModel


def identify(features: tuple[str, ...], hidden: bool = False) -> dict[str, object]:
    """Ask DoWhy for a backdoor set. A latent common cause must break identification."""
    graph = nx.DiGraph([("treat", "outcome")])
    for feature in (*features, *(("U",) if hidden else ())):
        graph.add_edges_from([(feature, "treat"), (feature, "outcome")])
    schema = pd.DataFrame(columns=[*features, "treat", "outcome"])
    model = CausalModel(data=schema, treatment="treat", outcome="outcome", graph=graph)
    estimand = model.identify_effect(proceed_when_unidentifiable=False)
    identified = estimand.estimands.get("backdoor") is not None
    adjustment = sorted(estimand.get_backdoor_variables() or []) if identified else []
    if identified == hidden or (identified and adjustment != sorted(features)):
        raise ValueError("unexpected DoWhy identification result")
    return {"edges": sorted(graph.edges), "backdoor": identified, "adjust": adjustment}
