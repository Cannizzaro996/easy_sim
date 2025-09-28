from easy_sim import *
from location import *
from job import *
import argparse

def gen_test_case(case_id):
    var_name = f"test{case_id}"
    if var_name in globals():
        return globals()[var_name]
    else:
        raise ValueError(f"No such test case: {var_name}")

if __name__ == "__main__":
    # parser = argparse.ArgumentParser()
    # parser.add_argument("case_id", type=int, help="Test case id")
    # args = parser.parse_args()
    # case_id = args.case_id

    case_id = 1
    placement = gen_test_case(case_id)
    jm = JobManager(placement, iter_num=1, rack_gpu=48)
    sm = SimManager(jm, latency=0.001, time_gap=1)

    # case_id = 2
    # placement = gen_test_case(case_id)
    # jm = JobManager(placement, iter_num=1, rack_gpu=48)
    # sm = SimManager(jm, latency=1, time_gap=1)

    
    # case_id = 3
    # placement = gen_test_case(case_id)
    # jm = JobManager(placement, iter_num=1, rack_gpu=48)
    # sm = SimManager(jm, latency=0.001, time_gap=10)

    
    # case_id = 4
    # placement = gen_test_case(case_id)
    # jm = JobManager(placement, iter_num=1, rack_gpu=48)
    # sm = SimManager(jm, latency=0.001, time_gap=10)

    
    # case_id = 5
    # placement = gen_test_case(case_id)
    # jm = JobManager(placement, iter_num=1, rack_gpu=48)
    # sm = SimManager(jm, latency=0.001, time_gap=10)

    # case_id = 7
    # placement = gen_test_case(case_id)
    # jm = JobManager(placement, iter_num=1, rack_gpu=64)
    # sm = SimManager(jm, latency=0.001, time_gap=1)

    # case_id = 8
    # placement = gen_test_case(case_id)
    # jm = JobManager(placement, iter_num=1, rack_gpu=64)
    # sm = SimManager(jm, latency=0.1, time_gap=1)
