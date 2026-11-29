import random
seed_base = 150

import simpy

import FISIE_classes as FC
from FISIE_classes import IoTDevices as IoT
from FISIE_classes import IIMSC
import AuditSelection as AS
import numpy as np
import csv

# Arrival Rates
oracle_AR = 1
IoT_AR = 50
oracle_iot_fraction =  oracle_AR/IoT_AR
VERBOSE = False
suffix = f"ar_{oracle_iot_fraction}_"
suffix = suffix.replace('.','-')
folder="sim"
Audit = None

fog_per = 500
num_strategies = 4

oracle_omega_min = 0.02
oracle_omega_max = 0.1
oracle_ar_dynamic = False

theta_r = 0.5
theta_d = 0.5

# Modify the oracle arrival rate
def arrival_rates(lower=True, dynamic=True):
    if dynamic:
        rand = np.random.uniform(0,1)
        if rand < 0.1:
            oracle_AR = oracle_omega_min*IoT_AR
        elif rand > 0.9:
            oracle_AR = oracle_omega_max*IoT_AR
        else:
            oracle_AR = (oracle_omega_min + (oracle_omega_max-oracle_omega_min)*rand)*IoT_AR
    else:
        if lower:
            oracle_AR = oracle_omega_min*IoT_AR
        else:
            oracle_AR = oracle_omega_max*IoT_AR


# Simpy Processes
def audit_selection_oracle(env):
    while True:
        interarrival = np.random.exponential(1./oracle_AR)
        yield env.timeout(interarrival)
        if not verify_continue(env):
            break # End
        if VERBOSE:
            print(f"Beginning full audit from oracle at {env.now}")
        fn = AS.audit_selection(fog_nodes)
        if VERBOSE:
            print(f"Selected fog node with id {fn.fog_id}")
        honesty_decision(env, fn)
        audit_observation(env,fn)
def audit_selection_iot(env):
    while True:
        interarrival = np.random.exponential(1./IoT_AR)
        yield env.timeout(interarrival)
        if not verify_continue(env):
            break # End
        if VERBOSE:
            print(f"Beginning partial verification from IoT at {env.now}")
        fn = AS.audit_selection(fog_nodes, False)
        if VERBOSE:
            print(f"Selected fog node with id {fn.fog_id}")
        honesty_decision(env, fn)
        audit_observation(env, fn, False)

def audit_observation(env, fog_node, oracle=True):
    passed_audit = True

    # Audit
    if oracle:
        if fog_node.honesty < 1:
            if VERBOSE:
                print(f"Fog node {fog_node.fog_id} failed Oracle audit at {env.now}")
            passed_audit = False
        else:
            if VERBOSE:
                print(f"Fog node {fog_node.fog_id} passed Oracle audit at {env.now}")
            #passed_audit = Truef
    else: # IoT

        eta = IoT.prob_pass_audit(fog_node)
        if random.random() > eta: # failure
            if VERBOSE:
                print(f"Fog node {fog_node.fog_id} failed IoT partial verification at {env.now}")
            passed_audit = False
        else:
            if VERBOSE:
                print(f"Fog node {fog_node.fog_id} passed IoT partial verification at {env.now}")
            #passed_audit = True
    global Audit
    Audit = FC.Audit(fog_node, oracle, passed_audit)
    #fog_node.update_rate(passed_audit)
    service_payment(env)
    reputation_update(env)


def reputation_update(env):
    fog_node = Audit.fog_node
    passed_audit = Audit.audit_pass
    ejected = False
    if passed_audit:
        if IIMSC.theta_r > 0:
            fog_node.reputation = min([fog_node.reputation + IIMSC.rep_inc, IIMSC.rep_max])
            fog_node.calc_reliability()
        if VERBOSE:
            print(f"Fog node {fog_node.fog_id} reputation increased to {fog_node.reputation} at {env.now}")
    else:
        if not Audit.type:
            if IIMSC.theta_r > 0:
                fog_node.reputation -= IIMSC.rep_dec
                fog_node.calc_reliability()
        if Audit.type: # oracle audit
            if IIMSC.theta_r > 0:
                fog_node.reputation -= IIMSC.rep_dec
            if IIMSC.theta_d > 0:
                fog_node.collateral -= IIMSC.collateral_dec
        if fog_node.collateral <= 0 or fog_node.reputation < IIMSC.rep_min:
            if VERBOSE:
                print(f"Fog node {fog_node.fog_id} is ejected from the system at {env.now}")
            fog_node.active = False
            ejected = True
        else:
            fog_node.calc_reliability()
            if VERBOSE:
                print(f"Fog node {fog_node.fog_id} has {fog_node.reputation} reputation and {fog_node.collateral} deposit remaining at {env.now}")
    state_update(env)


def honesty_decision(env, fog_node):
    if VERBOSE:
        print(f"Fog node {fog_node.fog_id} updating honesty at {env.now}")
    fog_node.update_honesty()
    # TODO

def state_update(env):
    fog_node = Audit.fog_node
    fn_strategy = fog_node.strategy
    if VERBOSE:
        print(f"Updating state at {env.now} for {fn_strategy.name} strategy")

    strat_fog_reps = [f.reputation for f in fog_nodes if f.active and f.strategy == fn_strategy]
    strat_fog_reps_coll_weighted = [f.reputation*f.collateral for f in fog_nodes if f.active and f.strategy == fn_strategy]
    strat_fog_collateral = [f.collateral for f in fog_nodes if f.active and f.strategy == fn_strategy]
    strat_fog_profits = [(f.profit) for f in fog_nodes
                                     if f.strategy == fn_strategy]
    # strat_fog_reliability = [((f.reputation-2)/8.*f.collateral/5.) for f in fog_nodes
    #                          if f.active and f.strategy == fn_strategy]

    strat_fog_honesty = [f.honesty for f in fog_nodes if f.active and f.strategy == fn_strategy]
    strat_rep_avg, fog_count = np.nan, 0
    #strat_rep_avg_cw = np.nan
    if len(strat_fog_reps) > 0:
        strat_rep_avg, fog_count = np.mean(strat_fog_reps), len(strat_fog_reps)

    strat_profit_avg = np.nan
    if len(strat_fog_profits) > 0:
        strat_profit_avg = np.mean(strat_fog_profits)
    # strat_reliability_avg = np.nan
    # if len(strat_fog_reliability) > 0:
    #     strat_reliability_avg = np.mean(strat_fog_reliability)
    strat_honesty_avg = np.nan
    if len(strat_fog_honesty) > 0:
        strat_honesty_avg = np.mean(strat_fog_honesty)
    strat_collateral_avg = np.nan
    if len(strat_fog_collateral) > 0:
        strat_collateral_avg = np.mean(strat_fog_collateral)

    # Append to csv

    new_row = [env.now, Audit.audit_cycle, fn_strategy.name, fog_count, strat_rep_avg, strat_collateral_avg, strat_profit_avg,  Audit.type, Audit.audit_pass]
    with open(csvfile_name, 'a', newline='') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(new_row)

def service_payment(env):
    fog_node = Audit.fog_node
    passed_audit = Audit.audit_pass
    oracle_audit = Audit.type
    # Service Payment
    cost, payment = IoT.cost_payment()
    fog_node.profit -= fog_node.honesty * cost
    if passed_audit or oracle_audit:
        fog_node.profit += payment
    if not passed_audit:
        fog_node.profit -= IIMSC.collateral_dec

def verify_continue(env):
    active_count = len([f for f in fog_nodes if f.active])
    if active_count <= 0:
        return False# Stop, all nodes ejected
    return True




for sim in range(0, 50):
    print(f"Simulation {sim}")
    random.seed = seed_base + sim
    # Reset Audit cycle count
    FC.Audit.audit_cycle = 0

    ####### Setup #######

    # f fog nodes per strategy (5)
    fog_nodes = [None]*(fog_per * num_strategies)
    for s in range(num_strategies):
        for f in range(fog_per):
            idx = f + s*fog_per
            fog_nodes[idx] = FC.FogNode(FC.Strategy(s))

    ###### State variables ######

    # Reputation over time
    rep_state = []
    # Payment - Cost over time
    payment_state = []
    # Store states in csv file
    fieldnames = ['Time', 'audit_cycle', 'strategy', 'fog_count', 'avg_reputation', 'avg_collateral', 'avg_profit',  'audit_type', 'audit_result']

    csvfile_name = "{}/fisie_state_data_{}{}.csv".format(folder,suffix, sim)
    with open(csvfile_name, 'w', newline='') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer = csv.writer(csvfile)
        for s in range(num_strategies):
            first_row = [0, 0, FC.Strategy(s).name, fog_per, IIMSC.rep_init, IIMSC.deposit,  0]
            writer.writerow(first_row)

    ######### Simpy #########
    env = simpy.Environment()
    env.process(audit_selection_oracle(env))
    env.process(audit_selection_iot(env))
    env.run(until=5000)