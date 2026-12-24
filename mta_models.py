"""
Multi-Touch Attribution Models
Implements: Heuristic, Logistic Regression, Graph-Based (E-CLOG), GRU-proxy (MLP sequence)
"""
import pandas as pd
import numpy as np
import networkx as nx
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import MultiLabelBinarizer


class MTAModels:
    def __init__(self, journeys_df):
        """journeys_df must have columns: user_id, path, has_converted, total_revenue"""
        self.df = journeys_df.copy()
        all_channels = set()
        for p in self.df['path']:
            for c in p.split(' > '):
                all_channels.add(c)
        self.channels = sorted(list(all_channels))

    # ── Heuristic Models ────────────────────────────────────
    def run_heuristic(self):
        results = {}
        converted = self.df[self.df['has_converted'] == 1]

        for _, row in converted.iterrows():
            path_list = row['path'].split(' > ')
            n = len(path_list)

            # First Touch
            results.setdefault('First Touch', {}).setdefault(path_list[0], 0)
            results['First Touch'][path_list[0]] += 1

            # Last Touch
            results.setdefault('Last Touch', {}).setdefault(path_list[-1], 0)
            results['Last Touch'][path_list[-1]] += 1

            # Linear
            for c in path_list:
                results.setdefault('Linear', {}).setdefault(c, 0)
                results['Linear'][c] += 1 / n

            # Time Decay
            weights = np.array([2 ** (i / max(n, 1)) for i in range(n)])
            weights = weights / weights.sum()
            for i, c in enumerate(path_list):
                results.setdefault('Time Decay', {}).setdefault(c, 0)
                results['Time Decay'][c] += weights[i]

        return pd.DataFrame(results).fillna(0)

    # ── Statistical Model (Logistic Regression) ─────────────
    def run_logistic_regression(self):
        mlb = MultiLabelBinarizer()
        X = mlb.fit_transform(self.df['path'].apply(lambda x: list(set(x.split(' > ')))))
        y = self.df['has_converted'].values

        model = LogisticRegression(max_iter=2000, C=1.0, solver='lbfgs')
        model.fit(X, y)

        importance = pd.Series(model.coef_[0], index=mlb.classes_)
        normed = importance.abs() / importance.abs().sum()
        return normed

    # ── Graph-Based Model (E-CLOG / Removal Effect) ─────────
    def run_graph_based(self):
        G = nx.DiGraph()

        for _, row in self.df.iterrows():
            path_list = row['path'].split(' > ')
            G.add_edge('START', path_list[0], weight=G.get_edge_data('START', path_list[0], {}).get('weight', 0) + 1)
            for i in range(len(path_list) - 1):
                u, v = path_list[i], path_list[i + 1]
                G.add_edge(u, v, weight=G.get_edge_data(u, v, {}).get('weight', 0) + 1)
            end_node = 'CONVERSION' if row['has_converted'] == 1 else 'NULL'
            G.add_edge(path_list[-1], end_node, weight=G.get_edge_data(path_list[-1], end_node, {}).get('weight', 0) + 1)

        centrality = nx.pagerank(G, weight='weight')
        channel_impact = {c: centrality.get(c, 0) for c in self.channels}
        total = sum(channel_impact.values())
        if total == 0:
            return pd.Series({c: 0 for c in self.channels})
        return pd.Series({k: v / total for k, v in channel_impact.items()})

    # ── Deep Learning Proxy (MLP as GRU substitute) ─────────
    def run_gru_proxy(self):
        """Uses an MLP with channel-presence features as a proxy for GRU sequence modeling.
        Performs ablation (removal) analysis to estimate channel importance."""
        mlb = MultiLabelBinarizer()
        X = mlb.fit_transform(self.df['path'].apply(lambda x: list(set(x.split(' > ')))))
        y = self.df['has_converted'].values

        model = MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=300, random_state=42)
        model.fit(X, y)

        original_pred = model.predict_proba(X)[:, 1].mean()

        impacts = {}
        for i, channel in enumerate(mlb.classes_):
            X_masked = X.copy()
            X_masked[:, i] = 0
            masked_pred = model.predict_proba(X_masked)[:, 1].mean()
            impacts[channel] = max(0, original_pred - masked_pred)

        total = sum(impacts.values())
        if total == 0:
            return pd.Series(impacts)
        return pd.Series({k: v / total for k, v in impacts.items()})

    # ── Markov Chain (Python fallback) ──────────────────────
    def run_markov_python(self):
        """Pure-Python Markov chain with removal effect analysis."""
        transitions = {}
        for _, row in self.df.iterrows():
            path_list = ['START'] + row['path'].split(' > ')
            end = 'CONVERSION' if row['has_converted'] == 1 else 'NULL'
            path_list.append(end)
            for i in range(len(path_list) - 1):
                u, v = path_list[i], path_list[i + 1]
                transitions.setdefault(u, {}).setdefault(v, 0)
                transitions[u][v] += 1

        # Build transition probability matrix
        trans_prob = {}
        for u in transitions:
            total = sum(transitions[u].values())
            trans_prob[u] = {v: count / total for v, count in transitions[u].items()}

        def conversion_prob(trans_p, max_steps=50):
            """Simulate conversion probability from START."""
            states = {'START': 1.0}
            for _ in range(max_steps):
                new_states = {}
                for state, prob in states.items():
                    if state in ('CONVERSION', 'NULL'):
                        new_states[state] = new_states.get(state, 0) + prob
                        continue
                    for next_state, t_prob in trans_p.get(state, {}).items():
                        new_states[next_state] = new_states.get(next_state, 0) + prob * t_prob
                states = new_states
            return states.get('CONVERSION', 0)

        full_prob = conversion_prob(trans_prob)

        # Removal effect for each channel
        removal_effects = {}
        for channel in self.channels:
            modified = {}
            for u in trans_prob:
                if u == channel:
                    continue
                modified[u] = {}
                remaining = {v: p for v, p in trans_prob[u].items() if v != channel}
                total = sum(remaining.values())
                if total > 0:
                    modified[u] = {v: p / total for v, p in remaining.items()}

            prob_without = conversion_prob(modified)
            removal_effects[channel] = max(0, full_prob - prob_without)

        total = sum(removal_effects.values())
        if total == 0:
            return pd.Series(removal_effects)
        return pd.Series({k: v / total for k, v in removal_effects.items()})
