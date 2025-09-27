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
    parser = argparse.ArgumentParser()
    parser.add_argument("case_id", type=int, help="Test case id")
    args = parser.parse_args()

    case_id = args.case_id
    placement = gen_test_case(case_id)
    jm = JobManager(placement, iter_num=1, rack_gpu=64)
    # flows = jm.gen_job_flows_for_easy_sim(latency=0.002)
    sm = SimManager(jm, latency=0.002, time_gap=50)
    # routing,job_flows = sm.test_ecmp()
    sm.test_www()
    # print(routing)
    # print(routing)
    # print([(f.src_gpu,f.dst_gpu) for f in job_flows[1][1]])