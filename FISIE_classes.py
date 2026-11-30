from scipy.stats import beta as BetaDist
import StrategyDistributions as BD
from StrategyDistributions import Strategy
from random import random
import numpy.random as np_rand
import numpy as np

# static
class IIMSC:
    rep_min = 2  # R_min
    rep_max = 10  # R_max
    rep_init = 7 # R_init
    rep_inc = 1  # r^+
    rep_dec = 2  # r^-
    collateral_dec = 1  # d^-
    deposit = 3  # D

    # default is 50/50
    theta_r = 0.5
    theta_d = 0.5

    @classmethod
    def theta(cls, r):
        if r < 0 or r > 1:
            raise ValueError("theta_r must be between 0 and 1")
        cls.theta_r = r
        cls.theta_d = 1-r

class Oracle:
    verification_costs = []
    payments = []

# static
class IoTDevices:
    alpha = 1
    beta = 10
    verification_costs = []
    payments=[]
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
        # if verification_factor >= 1: # No partial verification
        #     return 1
        # TODO check this
        if verification_factor > honesty_factor:
            return 0
        elif verification_factor == 0 or honesty_factor == 1:
            return 1
        else: # 0 < ell <= h < 1
            eta = (honesty_factor-verification_factor)/(1-verification_factor)
            if eta > honesty_factor:
                print("Error, eta > h")
            return eta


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
        self.reliability = self.calc_reliability()


        if self.strategy == Strategy.Opportunistic:
            self.alpha, self.beta = BD.initialize_ab(strat, self.reliability)
        else:
            self.alpha, self.beta = BD.initialize_ab(strat)

        #self.update_honesty() # initial honesty
        FogNode.fog_id+=1

    def calc_reliability(self):
        rep_standardized = (self.reputation - IIMSC.rep_min)/(IIMSC.rep_max - IIMSC.rep_min)
        col_standardized = self.collateral/IIMSC.deposit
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


class IoTFogEnv:
    PROFILES = {
        "dev": {
            "a": {"learning_rate": 0.01, "layers": 2},
            "b": {"timeout": 5, "retries": 1},
        },
        "prod": {
            "a": {"learning_rate": 0.001, "layers": 12},
            "b": {"timeout": 30, "retries": 5},
        },
    }

    def __init__(self, profile_name):
        cfg = self.PROFILES[profile_name]
        # ** unpacks the dictionary directly into keyword arguments
        self.a = A(**cfg["a"])
        self.b = B(**cfg["b"])

