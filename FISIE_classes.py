from scipy.stats import beta as BetaDist
import StrategyDistributions as BD
from StrategyDistributions import Strategy
from random import random
import numpy.random as np_rand
import numpy as np
import csv

# static
class Simulation:
    profile = ""
    filename = ""
    fileheaders = None

    @classmethod
    def initialize_profile(cls, profile_name, theta_r, omega_policy):
        cls.profile = profile_name
        IIMSC.theta(theta_r)
        IIMSC.set_omega_policy(omega_policy)

    @classmethod
    def initialize_file(cls, filename, fileheaders):
        cls.filename = filename
        cls.fileheaders = fileheaders

        with open(cls.filename, 'w', newline='') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=cls.fileheaders)
            writer.writeheader()

    @classmethod
    def append_to_file(cls, row):
        with open(cls.filename, 'a', newline='') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(row)

class IIMSC:
    rep_min = 2  # R_min
    rep_max = 10  # R_max
    rep_init = 6 # R_init
    rep_inc = 1  # r^+
    rep_dec = 2  # r^-
    collateral_dec = 1  # d^-
    deposit = 4  # D

    # default is 50/50
    theta_r = 0.5
    theta_d = 0.5
    # omega policy
    omega_policy="" # "mid", "min", "max", "dynamic"
    omega_min = 1
    omega_max = 5
    omega = omega_min

    # Arrival rates
    IoT_AR = 50
    oracle_AR = omega*IoT_AR # placeholder

    @classmethod
    def theta(cls, theta_r):
        if theta_r < 0 or theta_r > 1:
            raise ValueError("theta_r must be between 0 and 1")
        cls.theta_r = theta_r
        cls.theta_d = 1-theta_r

    @classmethod
    def set_omega_policy(cls, omega_policy):
        cls.omega_policy = omega_policy
        if omega_policy == "dynamic":
            cls.dynamic_omega() # sets lambda^O = omega*lambda^I
        else:
            if omega_policy == "mid":
                cls.omega = (cls.omega_min+cls.omega_max)/2
            elif omega_policy == "min":
                cls.omega = cls.omega_min
            elif omega_policy == "max":
                cls.omega = cls.omega_max
            cls.oracle_AR = cls.omega*cls.IoT_AR

    @classmethod
    def dynamic_omega(cls):
        s_avg = cls.average_reliability()
        cls.omega = cls.omega_min + (cls.omega_max - cls.omega_min) * s_avg
        cls.oracle_AR = cls.omega * cls.IoT_AR

    @classmethod
    def average_reliability(cls):
        fog_node_rels = [f.reliability for f in FogNodeSet.fog_nodes if f.active]
        return np.mean(fog_node_rels)

class Oracle:
    verification_costs = 0
    payments = 0

    @classmethod
    def verification(cls, ver_cost, payment=0):
        cls.verification_costs += ver_cost
        if payment > 0:
            cls.payments += 0  # todo check this

# static
class IoTDevices:
    alpha = 1
    beta = 10
    verification_costs = 0
    payments=0
    @staticmethod
    def partial_sample_length(request):
        # TODO
        if random() < 0.2: return 0
        return BetaDist.rvs(1, 10)

    @staticmethod
    def rep_threshold(self):
        return 10*BetaDist.rvs(2,5)

    @staticmethod
    def verification_pass_probability(honesty_factor, verification_factor):
        Audit.audit_cycle += 1
        if verification_factor > honesty_factor:
            return 0
        elif verification_factor == 0 or honesty_factor == 1:
            return 1
        else: # 0 < ell <= h < 1
            eta = (honesty_factor-verification_factor)/(1-verification_factor)
            if eta > honesty_factor:
                print("Error, eta > h")
            return eta

    @classmethod
    def verification(cls, ver_cost, payment=0):
        cls.verification_costs += ver_cost
        if payment > 0:
            cls.payments += 0 # todo check this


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
        self.profit = 0 # Accumulated payments
        self.active = True
        self.audit_total = 0
        self.audits_passed = 0
        self.pass_rate = np.nan
        self.reliability = self.calc_reliability() # in [0,1]


        if self.strategy == Strategy.Opportunistic:
            self.alpha, self.beta = BD.initialize_ab(strat, self.reliability)
        else:
            self.alpha, self.beta = BD.initialize_ab(strat)

        #self.update_honesty() # initial honesty
        FogNode.fog_id+=1

    def calc_reliability(self):
        rep_standardized = (self.reputation - IIMSC.rep_min)/(IIMSC.rep_max - IIMSC.rep_min)
        col_standardized = (self.collateral-IIMSC.collateral_dec)/(IIMSC.deposit-IIMSC.collateral_dec)
        return IIMSC.theta_r*rep_standardized + IIMSC.theta_d*col_standardized

    def update_ab_reactive(self, P):
        BD.reactive_ab(self.alpha, self.beta, P)
    def update_ab_opp(self):
        BD.opportunistic_ab(self.reliability)

    # def update_honesty(self):
    #     self.honesty = ...
    #     # TODO
    #     match self.strategy:
    #         case Strategy.Aggressive:
    #             self.honesty = BD.aggressive_strat()
    #         case Strategy.Conservative:
    #             self.honesty = BD.conservative_strat()
    #         case Strategy.Opportunistic:
    #             self.honesty = BD.opportunistic_strat(self.reliability)
    #         case Strategy.Reactive:
    #             self.honesty = BD.reactive_strat(self.reliability-self.reliability0)
    #
    #         case _:
    #             print("Not a valid strategy")
    #
    # def update_rate(self, audit_passed):
    #     self.audit_total += 1
    #     self.audits_passed += (audit_passed == 1)
    #     self.pass_rate = self.audits_passed / self.audit_total

    # Return honesty_factor \in [0,1]
    def process_request(self, request):
        honesty_factor = BD.beta_sample(self.alpha, self.beta)
        self.profit -= honesty_factor*request.cost

    def receive_payment(self, payment):
        self.profit += payment

class FogNodeSet:
    fog_nodes = []
    @classmethod
    def initialize_list(cls, fog_per, num_strategies):
        # f fog nodes per strategy (5)
        cls.fog_nodes = [None] * (fog_per * num_strategies)
        for s in range(num_strategies):
            for f in range(fog_per):
                idx = f + s * fog_per
                cls.fog_nodes[idx] = FogNode(Strategy(s))


class Audit:
    audit_cycle = 1
    def __init__(self, fog_node, request, oracle=True, audit_pass = True):
        self.fog_node = fog_node
        self.oracle = (oracle == True)
        self.audit_pass = (audit_pass == True)
        self.audit_cycle = Audit.audit_cycle
        self.request = request

class Request:
    req_id = 1
    def __init__(self):
        k1=5
        k2=0.2
        self.overhead = np_rand.gamma(10, 0.005) # The overhead
        self.size = k1*np_rand.gamma(2, 0.5) #\alpha = 3, \beta=5
        self.cost = self.overhead + k2* self.size
        # Gives expected cost of 1.05

        self.payment = self.cost * (1 + BetaDist.rvs(2, 10))

    def get_request(self):
        return [self.size, self.cost]


