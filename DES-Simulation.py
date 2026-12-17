import random
seed_base = 150

import simpy

import FISIE_classes as FC
from FISIE_classes import Simulation, IIMSC as SC, FogNodeSet, IoTDevices as IoT, Oracle, Request, Audit
import AuditSelection as AS
import numpy as np
import csv
from random import seed
import random
from StrategyDistributions import Strategy




VERBOSE = False
simulation = None
FNS = None # fog node set

fog_per = 250
num_strategies = len(Strategy)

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
        interarrival = np.random.exponential(1./SC.oracle_AR)
        yield env.timeout(interarrival)
        if not verify_continue(env):
            break # End
        if VERBOSE:
            print(f"Beginning full audit from oracle at {env.now}")
        # Generate a random Request
        req = Request()

        # Fog node selection
        fog_node = AS.audit_selection(FNS.fog_nodes)
        if VERBOSE:
            print(f"Selected fog node with id {fog_node.fog_id}")

        # Return fog honesty
        fog_node.process_request(req)

        # Verification costs
        FC.Oracle.verify_pay(req)

        # Observation
        audit = Audit(fog_node, req, oracle=True)
        audit.observation()
        Audits.append(audit)

        service_payment(env, audit)

        reliability_update(env, audit)

        state_update(env, audit)

    return

def audit_cycle_iot(env):
    while True:
        interarrival = np.random.exponential(1./SC.IoT_AR)
        yield env.timeout(interarrival)
        if not verify_continue(env):
            break # End
        if VERBOSE:
            print(f"Beginning partial verification from IoT at {env.now}")
        # Generate a random Request
        req = Request()
        # Select fog node
        fog_node = AS.audit_selection(FNS.fog_nodes, oracle=False) # IoT
        if VERBOSE:
            print(f"Selected fog node with id {fog_node.fog_id}")
        # Return fog honesty
        fog_node.process_request(req)
        # IoT partial fraction
        IoT.partial_sample_length(req)

        # Verification costs
        IoT.process_request(req)

        # Observation
        audit = Audit(fog_node, req, oracle=False)
        audit.observation()
        Audits.append(audit)

        # #eta_q = FC.IoTDevices.verification_pass_probability(h_fq, nu_q)
        # audit = None
        # if random() > eta_q: # fail audit
        #     audit = FC.Audit(fog_node, req, oracle=False, audit_pass=False)
        #     Audits.append(audit)
        # else:
        #     audit = FC.Audit(fog_node, req, oracle=False, audit_pass=True)
        #     Audits.append(audit)
        #
        #audit_observation(env, audit)
        service_payment(env, audit)

        reliability_update(env, audit)

        state_update(env, audit)

    return


def service_payment(env, audit):
    fog_node = audit.fog_node
    passed_audit = audit.audit_pass
    oracle_audit = audit.oracle
    P = 0
    # Service Payment
    if oracle_audit:
        payment = audit.request.payment
        fog_node.revenue += payment
        Oracle.payments += payment
        P=1

    elif passed_audit: # IoT case
        payment = audit.request.payment
        fog_node.revenue += payment
        IoT.payments += payment
        if fog_node.honesty < 1:
            IoT.false_payments += payment
        P=1

    if fog_node.strategy == Strategy.Reactive:
        fog_node.update_ab_reactive(P)


def reliability_update(env, audit):
    fog_node = audit.fog_node
    passed_audit = audit.audit_pass

    if passed_audit:
        if SC.theta_r > 0:
            fog_node.reputation = min([fog_node.reputation + SC.rep_inc, SC.rep_max])
            fog_node.calc_reliability()
        if VERBOSE:
            print(f"Fog node {fog_node.fog_id} reputation increased to {fog_node.reputation} at {env.now}")
    else:
        if not audit.oracle: #IoT
            if SC.theta_r > 0:
                fog_node.reputation -= SC.rep_dec
                #fog_node.calc_reliability()
        elif audit.oracle: # oracle audit
            if SC.theta_r > 0:
                fog_node.reputation -= SC.rep_dec
            if SC.theta_d > 0:
                fog_node.collateral -= SC.collateral_dec
            #fog_node.calc_reliability()
        if fog_node.collateral <= 0 or fog_node.reputation < SC.rep_min:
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
    if SC.omega_policy == "dynamic":
        SC.dynamic_omega()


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


    if simulation.profile == "strategy":
        fog_rel = [f.reliability for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        # strat_fog_reps = [f.reputation for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        # strat_fog_collateral = [f.collateral for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        fog_profits = [(f.revenue-f.costs) for f in FNS.fog_nodes
                       if f.strategy == fn_strategy]

        #strat_fog_honesty = [f.honesty for f in fog_nodes if f.active and f.strategy == fn_strategy]
        rel_avg, fog_count = np.nan, 0
        if len(fog_rel) > 0:
            rel_avg, fog_count = np.mean(fog_rel), len(fog_rel)

        profit_avg = np.nan
        if len(fog_profits) > 0:
            profit_avg = np.mean(fog_profits)

        # verification fraction
        vf = 0
        if audit.oracle:
            vf = 1
        else:
            vf = IoT.verification_fraction


        # Append to csv

        new_row = [env.now, audit.audit_cycle, fn_strategy.name, fog_count, rel_avg, profit_avg,  audit.oracle, audit.audit_pass, vf]
        simulation.append_to_file(new_row)

    elif simulation.profile == "ablation":
        fog_rel = [f.reliability for f in FNS.fog_nodes if f.active]
        rel_avg, fog_count = np.nan, 0
        if len(fog_rel) > 0:
            rel_avg, fog_count = np.mean(fog_rel), len(fog_rel)

        # strat_fog_reps = [f.reputation for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        # strat_fog_collateral = [f.collateral for f in FNS.fog_nodes if f.active and f.strategy == fn_strategy]
        verification_costs = IoT.verification_costs + Oracle.verification_costs

        # strat_fog_honesty = [f.honesty for f in fog_nodes if f.active and f.strategy == fn_strategy]

        fog_profits = [(f.revenue - f.costs) for f in FNS.fog_nodes]
        profit_avg = np.nan
        if len(fog_profits) > 0:
            profit_avg = np.mean(fog_profits)

        # false payment rate
        fpr = np.nan
        if IoT.payments == 0:
            fpr = 0
        else:
            fpr = IoT.false_payments / IoT.payments

        cumulative_false_payments = IoT.false_payments

        # Append to csv

        new_row = [env.now, audit.audit_cycle, fog_count, rel_avg, fpr, cumulative_false_payments, profit_avg, verification_costs,
                   audit.oracle, audit.audit_pass]
        simulation.append_to_file(new_row)

    elif simulation.profile == "oracle":

        if audit.oracle and SC.omega_policy == "reactive":
            SC.reactive_omega(audit.audit_pass)

        verification_costs = IoT.verification_costs + Oracle.verification_costs

        # strat_fog_honesty = [f.honesty for f in fog_nodes if f.active and f.strategy == fn_strategy]
        # active_fog = [f for f in FNS.fog_nodes if f.active]
        # fog_count = 0
        # fog_count = len(active_fog)
        #
        fog_rel = [f.reliability for f in FNS.fog_nodes if f.active]
        rel_avg, fog_count = np.nan, 0
        if len(fog_rel) > 0:
            rel_avg, fog_count = np.mean(fog_rel), len(fog_rel)

        # false payment rate
        fpr = np.nan
        if IoT.payments == 0:
            fpr = 0
        else:
            fpr = IoT.false_payments / IoT.payments
        cumulative_false_payments = IoT.false_payments

        # Append to csv

        new_row = [env.now, audit.audit_cycle, fog_count, rel_avg, SC.oracle_AR, verification_costs, fpr, cumulative_false_payments,
                   audit.oracle, audit.audit_pass]
        simulation.append_to_file(new_row)

    elif simulation.profile == "mixed":

        verification_costs = IoT.verification_costs + Oracle.verification_costs

        # strat_fog_honesty = [f.honesty for f in fog_nodes if f.active and f.strategy == fn_strategy]
        # active_fog = [f for f in FNS.fog_nodes if f.active]
        # fog_count = 0
        # fog_count = len(active_fog)
        #
        fog_rel = [f.reliability for f in FNS.fog_nodes if f.active]
        rel_avg, fog_count = np.nan, 0
        if len(fog_rel) > 0:
            rel_avg, fog_count = np.mean(fog_rel), len(fog_rel)

        fog_profits = [(f.revenue - f.costs) for f in FNS.fog_nodes]
        profit_avg = np.nan
        if len(fog_profits) > 0:
            profit_avg = np.mean(fog_profits)


        # false payment rate
        fpr = np.nan
        if IoT.payments == 0:
            fpr = 0
        else:
            fpr = IoT.false_payments / IoT.payments
        cumulative_false_payments = IoT.false_payments

        # Append to csv

        new_row = [env.now, audit.audit_cycle, fog_count, rel_avg, profit_avg, SC.oracle_AR, verification_costs, fpr, cumulative_false_payments,
                   audit.oracle, audit.audit_pass]
        simulation.append_to_file(new_row)


def verify_continue(env):
    active_count = len([f for f in FNS.fog_nodes if (f.active and f.strategy != Strategy.Honest)])
    if active_count <= 0:
        return False# Stop, all nodes ejected
    return True


class IoTFogEnv:
    PROFILES = {
        "strategy": {
            "theta_r": 0.5, "omega_policy": "mid"
        },
        "ablation": {
            "reponly": {"theta_r": 1, "omega_policy": "mid"},
            "colonly": {"theta_r": 0, "omega_policy": "mid"},
        },
        "oracle": {
            "min": {"theta_r": 0.5, "omega_policy": "min"},
            "max": {"theta_r": 0.5, "omega_policy": "max"},
            "dynamic": {"theta_r": 0.5, "omega_policy": "dynamic"},
            "reactive": {"theta_r": 0.5, "omega_policy": "reactive"},
        },
        "mixed": {
            "theta_r": 0.5, "omega_policy": "mid"
        }
    }

    def __init__(self, profile_name, subprofile=False):
        cfg = self.PROFILES[profile_name]
        # ** unpacks the dictionary directly into keyword arguments
        if subprofile:
            cfg = self.PROFILES[profile_name][subprofile]
        simulation.initialize_profile(profile_name, **cfg)









### Simulation #######################




for sim_n in range(0, 50): #(0, 50)
    print(f"Simulation {sim_n}")

    profiles = ['strategy', 'ablation', 'oracle', 'mixed']

    for profile in profiles:

        subprofiles = ['']

        if profile == "ablation":
            subprofiles = ['reponly', 'colonly']

        if profile == "oracle":
            subprofiles = ['dynamic', 'min', 'max', 'reactive']

        for sub in subprofiles:
            if len(sub)>0:
                print(sub)

            seed(seed_base + sim_n) #random seed
            Oracle.reset()
            IoT.reset()
            np.random.seed(seed_base + sim_n)


            simulation = Simulation()
            # initialize environment
            if len(sub) > 0:
                simProfile = IoTFogEnv(profile, sub)
            else:
                simProfile = IoTFogEnv(profile)
                print('Beginning {}'.format(profile))

            FNS = FogNodeSet(fog_per, num_strategies)
            SC.FNS = FNS
            if len(sub)>0 and sub == "dynamic":
                SC.dynamic_omega()


            # Reset Audit cycle count
            Audit.reset_ids()
            Audits = []


            ###### State variables ######

            # Reputation over time
            rep_state = []
            # Payment - Cost over time
            payment_state = []
            # Store states in csv file

            suffix = f"{profile}"
            if len(sub) > 0:
                suffix += f"_{sub}"
            folder = "sim"

            reliability_init = FNS.fog_nodes[0].reliability
            if simulation.profile == "strategy":
                csvfile_name = "{}/fisie_state_data_{}_{}.csv".format(folder, suffix, sim_n)
                fieldnames = ['Time', 'audit_cycle', 'strategy', 'fog_count', 'avg_reliability', 'avg_profit',  'oracle_audit', 'audit_passed', 'verification_fraction']
                simulation.initialize_file(csvfile_name, fieldnames)

                for s in range(num_strategies):
                    first_row = [0, 0, FC.Strategy(s).name, fog_per, reliability_init, 0, 0, np.nan, np.nan]
                    simulation.append_to_file(first_row)

            elif simulation.profile == "ablation":
                csvfile_name = "{}/fisie_state_data_{}_{}.csv".format(folder, suffix, sim_n)
                fieldnames = ['Time', 'audit_cycle', 'fog_count', 'avg_reliability', 'false_payment_rate', 'false_payments', 'avg_profit', 'verification_cost', 'oracle_audit',
                              'audit_passed']
                simulation.initialize_file(csvfile_name, fieldnames)

                first_row = [0, 0, (fog_per*num_strategies), reliability_init, np.nan, 0,0, 0, np.nan, np.nan]
                simulation.append_to_file(first_row)

            elif simulation.profile == "oracle":
                csvfile_name = "{}/fisie_state_data_{}_{}.csv".format(folder, suffix, sim_n)
                fieldnames = ['Time', 'audit_cycle', 'fog_count', 'avg_reliability', 'oracle_rate', 'verification_cost', 'false_payment_rate', 'false_payments', 'oracle_audit',
                              'audit_passed']
                simulation.initialize_file(csvfile_name, fieldnames)

                first_row = [0, 0, (fog_per * num_strategies), reliability_init, np.nan, 0, np.nan, 0, np.nan, np.nan]
                simulation.append_to_file(first_row)

            elif simulation.profile == "mixed":
                csvfile_name = "{}/fisie_state_data_{}_{}.csv".format(folder, suffix, sim_n)
                fieldnames = ['Time', 'audit_cycle', 'fog_count', 'avg_reliability', 'avg_profit', 'oracle_rate', 'verification_cost', 'false_payment_rate', 'false_payments', 'oracle_audit',
                              'audit_passed']
                simulation.initialize_file(csvfile_name, fieldnames)

                first_row = [0, 0, (fog_per * num_strategies), reliability_init, 0, np.nan, 0, np.nan, 0, np.nan, np.nan]
                simulation.append_to_file(first_row)


            ######### Simpy #########
            env = simpy.Environment()
            env.process(audit_cycle_oracle(env))
            env.process(audit_cycle_iot(env))
            env.run(until=10000)