"""Optional heavy-dependency extensions — Paper 2 (LNN) and Paper 3 (hierarchy).

Import these explicitly; they are NOT pulled in by `import apgi`.

    from apgi.extensions.liquid_network import LiquidNeuralNetwork
    from apgi.extensions.hierarchical import APGIHierarchy
    from apgi.extensions.multiscale import simulate_multiscale   # SSOT §12 (CFG-FULL)
"""

__all__ = ["liquid_network", "hierarchical", "multiscale"]
