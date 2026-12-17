from scipy.stats import beta as BetaDist
import StrategyDistributions as BD
from StrategyDistributions import Strategy
from random import random
import numpy.random as np_rand
import numpy as np
import csv

# static
class Simulation:

    def __init__(self):
        self.profile = None
        self.filename = None
        self.fileheaders = None

    def initialize_profile(self, profile_name, theta_r, omega_policy):
        self.profile = profile_name
        IIMSC.theta(theta_r)
        IIMSC.set_omega_policy(omega_policy)

    def initialize_file(self, filename, fileheaders):
        self.filename = filename
        self.fileheaders = fileheaders

        with open(self.filename, 'w', newline='') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=self.fileheaders)
            writer.writeheader()

    def append_to_file(self, row):
        with open(self.filename, 'a', newline='') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(row)

class IIMSC:
    rep_min = 2  # R_min
    rep_max = 10  # R_max
    rep_init = 6 # R_init
    rep_inc = 1  # r^+
    rep_dec = 2  # r^-
    collateral_dec = 1  # d^-
    deposit = 3  # D

    # default is 50/50
    theta_r = 0.5
    theta_d = 0.5
    # omega policy
    omega_policy="" # "mid", "min", "max", "dynamic", "reactive"
    omega_min = 0.02
    omega_max = 0.1
    omega = omega_min
    kappa = 0.25
    delta_omega = kappa*(omega_max - omega_min)

    # Arrival rates
    IoT_AR = 50
    oracle_AR = omega*IoT_AR # placeholder

    FNS = None

    @classmethod
    def theta(cls, theta_r):
        if theta_r < 0 or theta_r > 1:
            raise ValueError("theta_r must be between 0 and 1")
        cls.theta_r = theta_r
        cls.theta_d = 1-theta_r

    @classmethod
    def set_omega_policy(cls, omega_policy):
        cls.omega_policy = omega_policy
        # if omega_policy == "dynamic":
        #     cls.dynamic_omega() # sets lambda^O = omega*lambda^I
        if omega_policy == "mid" or omega_policy == "reactive":
            cls.omega = (cls.omega_min+cls.omega_max)/2
        elif omega_policy == "min":
            cls.omega = cls.omega_min
        elif omega_policy == "max":
            cls.omega = cls.omega_max
        cls.oracle_AR = cls.omega*cls.IoT_AR

    @classmethod
    def dynamic_omega(cls):
        s_avg = cls.average_reliability()
        cls.omega = cls.omega_max - (cls.omega_max - cls.omega_min) * s_avg
        cls.oracle_AR = cls.omega * cls.IoT_AR

    @classmethod
    def reactive_omega(cls, audit_pass):
        if audit_pass:
            cls.omega -= cls.delta_omega
        else:
            cls.omega += cls.delta_omega
        cls.omega = max(cls.omega_min, min(cls.omega_max, cls.omega))
        cls.oracle_AR = cls.omega * cls.IoT_AR

    @classmethod
    def average_reliability(cls):
        fog_node_rels = [f.reliability for f in cls.FNS.fog_nodes if f.active]
        return np.mean(fog_node_rels)

class Oracle:
    verification_costs = 0
    payments = 0

    @classmethod
    def reset(cls):
        cls.verification_costs = 0
        cls.payments = 0

    @classmethod
    def verify_pay(cls, request):
        cls.verification_costs += request.cost
        cls.payments += request.payment
        return
# static
class IoTDevices:
    alpha = 1
    beta = 10
    verification_costs = 0
    payments=0
    false_payments = 0

    verification_size = 0
    verification_fraction = None

    @classmethod
    def reset(cls):
        cls.verification_costs = 0
        cls.payments = 0
        cls.false_payments = 0
        cls.verification_size = 0
        cls.verification_fraction = None

    @classmethod
    def partial_sample_length(cls,request):
        if random() < 0.1:
            cls.verification_size =  0
        cls.verification_size = np_rand.gamma(1, 0.05)
        cls.verification_fraction = cls.verification_size/request.size
        return

    @classmethod
    def process_request(cls,request):
        cls.verification_costs += request.cost * cls.verification_fraction
        return

    # todo payment released?

    @staticmethod
    def rep_threshold(self):
        return 10*BetaDist.rvs(2,5)


class FogNode:
    fog_id = 0
    def __init__(self, strat):
        self.fog_id = FogNode.fog_id
        self.reputation = IIMSC.rep_init
        self.kappa = 2
        self.honesty = 0
        self.threshold = 0
        self.strategy = strat
        self.collateral = IIMSC.deposit
        self.costs = 0
        self.revenue = 0 # Accumulated payments
        self.active = True
        self.audit_total = 0
        self.audits_passed = 0
        self.pass_rate = np.nan

        self.reliability = None
        self.calc_reliability() # in [0,1]

        self.alpha = -1
        self.beta = -1
        if self.strategy == Strategy.Opportunistic:
            self.alpha, self.beta = BD.initialize_ab(strat, self.reliability)
        elif self.strategy == Strategy.Honest:
            self.alpha, self.beta = None, None # ensures we get an error if we try to call Beta
            self.honesty = 1 # fixed
        else:
            self.alpha, self.beta = BD.initialize_ab(strat)

        #self.update_honesty() # initial honesty
        FogNode.fog_id+=1

    def calc_reliability(self):
        rep_standardized = (self.reputation - IIMSC.rep_min)/(IIMSC.rep_max - IIMSC.rep_min)
        col_standardized = (self.collateral-IIMSC.collateral_dec)/(IIMSC.deposit-IIMSC.collateral_dec)
        self.reliability = IIMSC.theta_r*rep_standardized + IIMSC.theta_d*col_standardized

    def update_ab_reactive(self, P):
        BD.reactive_ab(self.alpha, self.beta, P)
    def update_ab_opp(self):
        BD.opportunistic_ab(self.reliability)

    def process_request(self, request):
        if self.strategy != Strategy.Honest:
            self.honesty = BD.beta_sample(self.alpha, self.beta)
        self.costs += self.honesty * request.cost
        return

    def receive_payment(self, payment):
        self.revenue += payment

    def audit_results(self, audit_pass = False):
        self.audit_total += 1
        if audit_pass:
            self.audits_passed += 1

class FogNodeSet:

    def __init__(self, fog_per, num_strategies):
        # f fog nodes per strategy (5)
        self.fog_nodes = [None] * (fog_per * num_strategies)
        for s in range(num_strategies):
            for f in range(fog_per):
                idx = f + s * fog_per
                self.fog_nodes[idx] = FogNode(Strategy(s))


class Audit:
    audit_id = 1
    pass_id = 1
    @staticmethod
    def reset_ids():
        Audit.audit_id = 1
        Audit.pass_id = 1

    def __init__(self, fog_node, request, oracle=True):
        if (not oracle and IoTDevices.verification_fraction > 0) or oracle:
            self.audit_cycle = Audit.audit_id
            Audit.audit_id += 1
        else:
            self.audit_cycle = -1*Audit.pass_id
            Audit.pass_id += 1

        self.fog_node = fog_node
        self.oracle = (oracle == True)
        self.request = request
        self.audit_pass = None

    def observation(self):
        honesty_factor = self.fog_node.honesty
        if self.oracle:
            if honesty_factor < 1:
                self.audit_pass = False
            else:
                self.audit_pass = True
        else: #IoT
            verification_factor = IoTDevices.verification_fraction
            if verification_factor > honesty_factor:
                self.audit_pass = False
            elif verification_factor == 0 or honesty_factor == 1:
                self.audit_pass = True
            else:  # 0 < ell <= h < 1
                eta = (honesty_factor - verification_factor) / (1 - verification_factor)
                if eta > honesty_factor:
                    print("Error, eta > h")

                if random() < eta:
                    self.audit_pass = True
                else:
                    self.audit_pass = False

        # Update fog stats
        self.fog_node.audit_results(self.audit_pass)



class Request:
    req_id = 1
    def __init__(self):
        k1=5
        k2=0.2
        self.size = k1*np_rand.gamma(2, 0.5) #\alpha = 2, \beta=0.5
        self.cost = k2* self.size
        # Gives expected cost of 1.05

        self.payment = self.cost * (1 + BetaDist.rvs(2, 20))

    def get_request(self):
        return [self.size, self.cost]


