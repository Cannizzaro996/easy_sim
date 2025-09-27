from job import *

class SimManager:
    def __init__(self,jm:JobManager,latency=0.1,time_gap=10):
        self.jm = jm
        self.latency = latency
        self.time_gap = time_gap
        # self.test_ecmp()
        # self.test_crux()
        # self.test_www()
    
    def test_ecmp(self):
        print(f'test_ecmp')
        jm = self.jm
        job_list, job_flows = jm.gen_job_flows_for_easy_sim(latency=self.latency)
        routing = jm.gen_ecmp_routing(job_flows)
        # print([(f.src_gpu,f.dst_gpu,routing[(f.src_gpu,f.dst_gpu)]) for f in job_flows[0][1]])
        sim = Sim(jm.job_name_list,job_flows)
        sim.sim_run(time_gap=self.time_gap)
        return routing,job_flows

    def test_crux(self):
        print(f'test_crux')
        jm = self.jm
        job_list, job_flows = jm.gen_job_flows_for_easy_sim(latency=self.latency)
        jm.gen_crux_routing(job_flows)
        sim = Sim(jm.job_name_list,job_flows)
        sim.sim_run(time_gap=self.time_gap)

    def test_www(self):
        print(f'test_www')
        jm = self.jm
        job_list, job_flows = jm.gen_job_flows_for_easy_sim(latency=self.latency)

        routing = jm.gen_www_routing(job_flows)
        # print(routing)
        for job_idx, job_flow in enumerate(job_flows):
            sim = Sim([jm.job_name_list[job_idx]],[job_flow])
            sim.sim_run(time_gap=self.time_gap)

    def analyze(self):
        pass

class Sim:
    def __init__(self,job_name_list,job_flows:list[list[Flow]]):
        self.job_name_list = job_name_list
        self.job_num = len(job_name_list)
        self.job_flows = job_flows

    def sim_run(self, time_gap = 10):
        job_finish = [0 for _ in range(self.job_num)]
        job_actice_flow = [set() for _ in range(self.job_num)]
        job_pending_flows = [set() for _ in range(self.job_num)]
        cluster_pending_flows = set()
        job_curr_comm_stage = [0 for _ in range(self.job_num)]
        cluster_active_flows = set()
        job_id_mapping = {name:id for id, name in enumerate(self.job_name_list)}

        for job_idx in range(self.job_num):
            for f in self.job_flows[job_idx][0]:
                if f.depend_id == -1:
                    if f.remain_comp_time <= 0:
                        job_actice_flow[job_idx].add(f)
                        cluster_active_flows.add(f)
                        f.launch_time = 0
                    else:
                        job_pending_flows[job_idx].add(f)
                        cluster_pending_flows.add(f)

        # 单位是us
        curr_time = 0
        last_active_flows = set()
        last_flow_bw = []
        
        change_flag = True 
        while sum(job_finish) != self.job_num:
            # 检查有没有计算好的流
            min_remain_time = 10000
            if len(cluster_active_flows) == 0:
                for f in cluster_pending_flows:
                    min_remain_time = min(min_remain_time,f.remain_comp_time)
                if min_remain_time != 10000:
                    curr_time += min_remain_time * 1000
                    for job_idx in range(self.job_num):
                        new_f_set = set()
                        for f in job_pending_flows[job_idx]:
                            if f.remain_comp_time <= min_remain_time:
                                f.remain_comp_time = 0
                                job_actice_flow[job_idx].add(f)
                                cluster_active_flows.add(f)
                                new_f_set.add(f)
                                f.launch_time = curr_time
                                change_flag = True     
                        job_pending_flows[job_idx] -= new_f_set
                        cluster_pending_flows -= new_f_set
            else:
                for job_idx in range(self.job_num):
                    new_f_set = set()
                    for f in job_pending_flows[job_idx]:
                        if f.remain_comp_time <= 0:
                            job_actice_flow[job_idx].add(f)
                            cluster_active_flows.add(f)
                            new_f_set.add(f)
                            f.launch_time = curr_time
                            change_flag = True 
                        else:
                            f.remain_comp_time -= time_gap * 1e-3
                    job_pending_flows[job_idx] -= new_f_set
                    cluster_pending_flows -= new_f_set

            curr_time += time_gap

            if change_flag == True:
                active_flows, flow_bw = self.alloc_bandwidth(cluster_active_flows)
                last_active_flows, last_flow_bw = active_flows, flow_bw
            else:
                active_flows, flow_bw = last_active_flows, last_flow_bw

            finish_flow_set = set()
            for f_idx, f in enumerate(active_flows):
                f.remain_flow_size -= flow_bw[f_idx] * time_gap / 1000
                f.remain_flow_size = max(0,f.remain_flow_size)
                if f.remain_flow_size <= 0:
                    finish_flow_set.add(f)
                    f.finish_time = curr_time

            change_flag = False 
            for f in finish_flow_set:
                nf = f.next_flow
                j_id = job_id_mapping[f.job_name]
                job_actice_flow[j_id].discard(f)
                if f in cluster_active_flows:
                    change_flag = True
                cluster_active_flows.discard(f)
                if nf:
                    if nf.remain_comp_time <= 0:
                        change_flag = True
                        job_actice_flow[j_id].add(nf)
                        cluster_active_flows.add(nf)
                        nf.launch_time = curr_time
                    else:
                        job_pending_flows[j_id].add(nf)
                        cluster_pending_flows.add(nf)

            for j_id in range(self.job_num):
                if len(job_actice_flow[j_id]) + len(job_pending_flows[j_id]) == 0:
                    job_curr_comm_stage[j_id] += 1
                    if job_curr_comm_stage[j_id] < len(self.job_flows[j_id]):
                        for new_f in self.job_flows[j_id][job_curr_comm_stage[j_id]]:
                            if new_f.depend_id == -1:
                                if new_f.remain_comp_time <= 0:
                                    change_flag = True
                                    job_actice_flow[j_id].add(new_f)
                                    cluster_active_flows.add(new_f)
                                    new_f.launch_time = curr_time
                                else:
                                    job_pending_flows[j_id].add(new_f)
                                    cluster_pending_flows.add(new_f)
                    else:
                        job_finish[j_id] = 1
        print(curr_time)

    def alloc_bandwidth(self, active_flows):
        active_flows = list(active_flows)
        links = set()
        for f in active_flows:
            for l in f.path:
                links.add(l)
        links = list(links)
        link_id_mapping = {l:id for id,l in enumerate(links)}

        flow_bw = [0 for _ in range(len(active_flows))]
        flow_status = [1 for _ in range(len(active_flows))]
        path_status = [1 for _ in range(len(links))]
        path_remain_bw = [100 for _ in range(len(links))]
        paths_flow_set = [set() for _ in range(len(links))]

        for flow_idx, f in enumerate(active_flows):
            for l in f.path:
                link_id = link_id_mapping[l]
                paths_flow_set[link_id].add(flow_idx)

        while sum(flow_status) != 0:
            alloc_bw = 500
            path_id_set = set()
            flow_id_set = set()
            for path_idx, flow_set in enumerate(paths_flow_set):
                if path_status[path_idx] == 1 and alloc_bw > path_remain_bw[path_idx] / len(flow_set):
                    alloc_bw = path_remain_bw[path_idx] / len(flow_set)
            
            for path_idx, flow_set in enumerate(paths_flow_set):
                if path_status[path_idx] == 1 and alloc_bw == path_remain_bw[path_idx] / len(flow_set):
                    path_id_set.add(path_idx)
                    flow_id_set.update(flow_set)

            for flow_id in flow_id_set:
                flow_bw[flow_id] += alloc_bw
                flow_status[flow_id] = 0

            for path_id in range(len(paths_flow_set)):
                dis = set()
                for f in paths_flow_set[path_id]:
                    if f in flow_id_set:
                        dis.add(f)
                        path_remain_bw[path_id] -= alloc_bw
                paths_flow_set[path_id] -= dis
                if len(paths_flow_set[path_id]) == 0:
                    path_status[path_id] = 0

        return active_flows, flow_bw