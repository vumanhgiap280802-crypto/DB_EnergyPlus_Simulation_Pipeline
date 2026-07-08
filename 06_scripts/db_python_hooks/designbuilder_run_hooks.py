import sys


HOOK_DIR = r"C:\Users\ASUS\Desktop\Design Builder\Script\DB_Generic_Simulation_Workspace\06_scripts\db_python_hooks"
if HOOK_DIR not in sys.path:
    sys.path.insert(0, HOOK_DIR)


def share_designbuilder_context(hook_module):
    if "api_environment" in globals():
        hook_module.api_environment = globals().get("api_environment")
    if "active_building" in globals():
        hook_module.active_building = globals().get("active_building")


def before_energy_idf_generation():
    import before_energy_idf_generation

    share_designbuilder_context(before_energy_idf_generation)
    before_energy_idf_generation.run_before_energy_idf_generation()


def before_energy_simulation():
    import before_energy_simulation

    share_designbuilder_context(before_energy_simulation)
    before_energy_simulation.run_before_energy_simulation()


def after_energy_simulation():
    import after_energy_simulation

    share_designbuilder_context(after_energy_simulation)
    after_energy_simulation.run_after_energy_simulation()
