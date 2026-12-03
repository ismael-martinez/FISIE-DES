import random
seed_base = 150

import simpy

import FISIE_classes as FC
from FISIE_classes import IoTDevices as IoT
from FISIE_classes import Simulation, IIMSC, FogNodeSet as FNS, IoTDevices, Oracle
import AuditSelection as AS
import numpy as np
import csv
from random import random, seed
from StrategyDistributions import Strategy





# todo fix
# Arrival Rates
# oracle_AR = 1
# IoT_AR = 50
# oracle_iot_fraction =  oracle_AR/IoT_AR
VERBOSE = False
# Audit = None

fog_per = 5
num_strategies = 4

# oracle_omega_min = 0.02
# oracle_omega_max = 0.1
# oracle_ar_dynamic = False

# theta_r = 0.5
# theta_d = 0.5

Audits = []



# Simpy Processes
def audit_cycle_oracle(env):
    while True:
        # Oracle Arrival
        interarrival = np.random.exponential(1./IIMSC.oracle_AR)
        yield env.timeout(interarrival)
        if not verify_continue(env):
            break # End
        if VERBOSE:
            print(f"Beginning full audit from oracle at {env.now}")
        # Generate a random Request
        req = FC.Request()

        # Fog node selection
        fog_node = AS.audit_selection(FNS.fog_nodes)
        if VERBOSE:
            print(f"Selected fog node with id {fog_node.fog_id}")

        # Return fog honesty
        h_fq = fog_node.process_request(req)

        # Verification costs
        verification_cost = req.cost
        FC.Oracle.verification(verification_cost)

        # Observation
        audit = None
        if h_fq < 1:  # fail audit
            audit = FC.Audit(fog_node, req, oracle=True, audit_pass=False)
            Audits.append(audit)
        else:
            audit = FC.Audit(fog_node, req, oracle=False, audit_pass=True)
            Audits.append(audit)

        service_payment(env, audit)

        reliability_update(env, audit)

        state_update(env, audit)


def audit_cycle_iot(env):
    while True:
        interarrival = np.random.exponential(1./IIMSC.IoT_AR)
        yield env.timeout(interarrival)
        if not verify_continue(env):
            break # End
        if VERBOSE:
            print(f"Beginning partial verification from IoT at {env.now}")
        # Generate a random Request
        req = FC.Request()
        # Select fog node
        fog_node = AS.audit_selection(FNS.fog_nodes, oracle=False) # IoT
        if VERBOSE:
            print(f"Selected fog node with id {fog_node.fog_id}")
        # Return fog honesty
        h_fq = fog_node.process_request(req)
        # IoT partial fraction
        nu_q = FC.IoTDevices.partial_sample_length(req) # TODO Check this

        # Verification costs
        verification_cost = nu_q*req.cost
        FC.IoTDevices.verification(verification_cost)

        # Observation
        eta_q = FC.IoTDevices.verification_pass_probability(h_fq, nu_q)
        audit = None
        if random() > eta_q: # fail audit
            audit = FC.Audit(fog_node, req, oracle=False, audit_pass=False)
            Audits.append(audit)
        else:
            audit = FC.Audit(fog_node, req, oracle=False, audit_pass=True)
            Audits.append(audit)

        #audit_observation(env, audit)
        service_payment(env, audit)

        reliability_update(env, audit)

        state_update(env, audit)


def service_payment(env, audit):
    fog_node = audit.fog_node
    passed_audit = audit.audit_pass
    oracle_audit = audit.oracle
    P = 0
    # Service Payment
    if oracle_audit:
        payment = audit.request.payment
        fog_node.revenue += payment
        FC.Oracle.payments += payment
        P=1

    elif passed_audit: # IoT case
        payment = audit.request.payment
        fog_node.revenue += payment
        FC.IoTDevices.payments += payment
        P=1

    if audit.fog_node.strategy == Strategy.Reactive:
        audit.fog_node.update_ab_reactive(P)


def reliability_update(env, audit):
    fog_node = audit.fog_node
    passed_audit = audit.audit_pass

    if passed_audit:
        if IIMSC.theta_r > 0:
            fog_node.reputation = min([fog_node.reputation + IIMSC.rep_inc, IIMSC.rep_max])
            fog_node.calc_reliability()
        if VERBOSE:
            print(f"Fog node {fog_node.fog_id} reputation increased to {fog_node.reputation} at {env.now}")
    else:
        if not audit.oracle:
            if IIMSC.theta_r > 0:
                fog_node.reputation -= IIMSC.rep_dec
                fog_node.calc_reliability()
        if audit.oracle: # oracle audit
            if IIMSC.theta_r > 0:
                fog_node.reputation -= IIMSC.rep_dec
            if IIMSC.theta_d > 0:
                fog_node.collateral -= IIMSC.collateral_dec
        if fog_node.collateral <= 0 or fog_node.reputation < IIMSC.rep_min:
            if VERBOSE:
                print(f"Fog node {fog_node.fog_id} is ejected from the system at {env.now}")
            fog_node.active = False

        else:
            fog_node.calc_reliability()
            if VERBOSE:
                print(f"Fog node {fog_node.fog_id} has {fog_node.reputation} reputation and {fog_node.collateral} deposit remaining at {env.now}")

    # Update adaptive profiles
    if audit.fog_node.strategy == Strategy.Opportunistic:
        audit.fog_node.update_ab_opp()
    if IIMSC.omega_policy == "dynamic":
        IIMSC.dynamic_omega()


# def audit_observation(env, audit):
#
#     if VERBOSE:
#         if audit.type: # oracle
#             if audit.pass_audit:
#                 print(f"Fog node {audit.fog_node.fog_id} failed Oracle audit at {env.now}")
#             else:
#                 print(f"Fog node {audit.fog_node.fog_id} passed Oracle audit at {env.now}")
#
#         else: # IoT
#             if audit.pass_audit:
#                 print(f"Fog node {audit.fog_node.fog_id} failed IoT partial verification at {env.now}")
#             else:
#                 print(f"Fog node {audit.fog_node.fog_id} passed IoT partial verification at {env.now}")
#

#
# def honesty_decision(env, fog_node):
#     if VERBOSE:
#         print(f"Fog node {fog_node.fog_id} updating honesty at {env.now}")
#     fog_node.update_honesty()
#     # TODO other states

def state_update(env, audit):
    fog_node = audit.fog_node
    fn_strategy = fog_node.strategy
    if VERBOSE:
        print(f"Updating state at {env.now} for {fn_strategy.name} strategy")


    if Simulation.profile == "strategy":
        fog_rel = [f.reliability for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        # strat_fog_reps = [f.reputation for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        # strat_fog_collateral = [f.collateral for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        fog_profits = [(f.revenue) for f in FNS.fog_nodes
                       if f.strategy == fn_strategy]

        #strat_fog_honesty = [f.honesty for f in fog_nodes if f.active and f.strategy == fn_strategy]
        rel_avg, fog_count = np.nan, 0
        if len(fog_rel) > 0:
            rel_avg, fog_count = np.mean(fog_rel), len(fog_rel)

        profit_avg = np.nan
        if len(fog_profits) > 0:
            profit_avg = np.mean(fog_profits)

        # Append to csv

        new_row = [env.now, audit.audit_cycle, fn_strategy.name, fog_count, rel_avg, profit_avg,  audit.oracle, audit.audit_pass]
        FC.Simulation.append_to_file(new_row)

    elif Simulation.profile == "ablation":
        fog_rel = [f.reliability for f in FNS.fog_nodes if f.active]
        # strat_fog_reps = [f.reputation for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        # strat_fog_collateral = [f.collateral for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        fog_profits = [(f.revenue) for f in FNS.fog_nodes]

        # strat_fog_honesty = [f.honesty for f in fog_nodes if f.active and f.strategy == fn_strategy]
        rel_avg, fog_count = np.nan, 0
        if len(fog_rel) > 0:
            rel_avg, fog_count = np.mean(fog_rel), len(fog_rel)

        profit_avg = np.nan
        if len(fog_profits) > 0:
            profit_avg = np.mean(fog_profits)

        # Append to csv

        new_row = [env.now, audit.audit_cycle, fog_count, rel_avg, profit_avg,
                   audit.oracle, audit.audit_pass]
        FC.Simulation.append_to_file(new_row)

    elif Simulation.profile == "oracle":
        verification_costs = IoTDevices.verification_costs + Oracle.verification_costs
        false_payments = IoTDevices.payments + Oracle.payments

        # strat_fog_honesty = [f.honesty for f in fog_nodes if f.active and f.strategy == fn_strategy]
        active_fog = [f for f in FNS.fog_nodes if f.active]
        fog_count = 0
        fog_count = len(active_fog)

        # Append to csv

        new_row = [env.now, audit.audit_cycle, fog_count, verification_costs, false_payments,
                   audit.oracle, audit.audit_pass]
        FC.Simulation.append_to_file(new_row)


def verify_continue(env):
    active_count = len([f for f in FNS.fog_nodes if f.active])
    if active_count <= 0:
        return False# Stop, all nodes ejected
    return True


class IoTFogEnv:
    PROFILES = {
        "strategy": {
            "theta_r": 0.5, "omega_policy": "mid"
        },
        "ablation": {
            "rep_only": {"theta_r": 1, "omega_policy": "mid"},
            "col_only": {"theta_r": 0, "omega_policy": "mid"},
            "mixed": {"theta_r": 0.5, "omega_policy": "mid"},
        },
        "oracle": {
            "min": {"theta_r": 0.5, "omega_policy": "min"},
            "max": {"theta_r": 0.5, "omega_policy": "max"},
            "dynamic": {"theta_r": 0.5, "omega_policy": "dynamic"},
        }
    }

    def __init__(self, profile_name, subprofile=False):
        cfg = self.PROFILES[profile_name]
        # ** unpacks the dictionary directly into keyword arguments
        if subprofile:
            cfg = self.PROFILES[profile_name][subprofile]
        Simulation.initialize_profile(profile_name, **cfg)





### Simulation #######################

profile = "strategy"
subprofile = None

for sim in range(0, 5):
    print(f"Simulation {sim}")
    seed(seed_base + sim)
    # Reset Audit cycle count
    FC.Audit.audit_cycle = 0

    ####### Setup #######

    # # f fog nodes per strategy (5)
    # fog_nodes = [None]*(fog_per * num_strategies)
    # for s in range(num_strategies):
    #     for f in range(fog_per):
    #         idx = f + s*fog_per
    #         fog_nodes[idx] = FC.FogNode(FC.Strategy(s))
    FC.FogNodeSet.initialize_list(fog_per, num_strategies)

    ###### State variables ######

    # Reputation over time
    rep_state = []
    # Payment - Cost over time
    payment_state = []
    # Store states in csv file

    suffix = f"ar_{profile}"
    if subprofile is not None:
        suffix += f"_{subprofile}"
    folder = "sim"

    # initialize environment
    simProfile = IoTFogEnv("strategy")

    reliability_init = FNS.fog_nodes[0].reliability
    if FC.Simulation.profile == "strategy":
        csvfile_name = "{}/fisie_state_data_{}_{}.csv".format(folder,suffix, sim)
        fieldnames = ['Time', 'audit_cycle', 'strategy', 'fog_count', 'avg_reliability', 'avg_profit',  'audit_type', 'audit_result']
        FC.Simulation.initialize_file(csvfile_name, fieldnames)

        for s in range(num_strategies):
            first_row = [0, 0, FC.Strategy(s).name, fog_per, reliability_init, 0, np.nan, np.nan]
            FC.Simulation.append_to_file(first_row)

    elif FC.Simulation.profile == "ablation":
        csvfile_name = "{}/fisie_state_data_{}_{}.csv".format(folder, suffix, sim)
        fieldnames = ['Time', 'audit_cycle', 'fog_count', 'avg_reliability', 'avg_profit', 'audit_type',
                      'audit_result']
        FC.Simulation.initialize_profile(csvfile_name, fieldnames)

        first_row = [0, 0, (fog_per*num_strategies), reliability_init, 0, np.nan, np.nan]
        FC.Simulation.append_to_file(first_row)

    elif FC.Simulation.profile == "oracle":
        csvfile_name = "{}/fisie_state_data_{}_{}.csv".format(folder, suffix, sim)
        fieldnames = ['Time', 'audit_cycle', 'fog_count', 'verification_cost', 'false_payments', 'audit_type',
                      'audit_result']
        FC.Simulation.initialize_profile(csvfile_name, fieldnames)

        first_row = [0, 0, (fog_per * num_strategies), 0, 0, np.nan, np.nan]
        FC.Simulation.append_to_file(first_row)


    ######### Simpy #########
    env = simpy.Environment()
    env.process(audit_cycle_oracle(env))
    env.process(audit_cycle_iot(env))
    env.run(until=5000)