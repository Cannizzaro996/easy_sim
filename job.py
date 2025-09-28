import numpy as np
from collections import defaultdict
import queue
from hk import HopcroftKarp
import zlib
import math

class JobManager:
    def __init__(self,placement,iter_num,rack_gpu):
        self.placement = placement
        self.job_gpu_dict, self.gpu_mapping, self.job_name_list = self.gen_job_gpu_mapping(placement)
        self.iter_num = iter_num
        self.rack_gpu = rack_gpu
        self.rack_num = math.ceil(len(placement) * 8 / rack_gpu)
        self.job_num = len(self.job_name_list)

    def gen_job_gpu_mapping(self,placement):
        job_gpu_dict = defaultdict(int)
        gpu_mapping = defaultdict(dict)
        # rack_server = self.rack_gpu // 8
        job_names = set()
        for server_idx, job_name in enumerate(placement):
            if job_name != -1:
                job_names.add(job_name)
                gpu_off = server_idx * 8
                for curr_gpu in range(8):
                    gpu_mapping[job_name].update({job_gpu_dict[job_name]: gpu_off + curr_gpu})
                    job_gpu_dict[job_name] += 1
        job_names = sorted(list(job_names))
        # print(job_gpu_dict, gpu_mapping)
        return job_gpu_dict, gpu_mapping, job_names
    
    def gen_www_routing(self,job_flows):
        routing = defaultdict(dict)
        rack_gpu = self.rack_gpu
        cluster_gpu = self.rack_gpu * self.rack_num
        # print(rack_gpu)
        for job_idx in range(self.job_num):
            for stage_flow in job_flows[job_idx]:
                pairs = sorted(list(set([(f.src_gpu,f.dst_gpu) for f in stage_flow])))
                hk = HopcroftKarp(cluster_gpu, self.rack_gpu,pairs)
                stage_routing = hk.run()
                # print(stage_routing)
                for f in stage_flow:
                    s = f.src_gpu
                    d = f.dst_gpu
                    routing[(s,d)] = stage_routing[s,d]
                    if s // rack_gpu == d // rack_gpu:
                        f.path = [
                            (f'g{s}',f'l{s // rack_gpu}'),
                            (f'l{d // rack_gpu}',f'g{d}'),
                            ]
                    else:
                        f.path = [
                            (f'g{s}',f'l{s // rack_gpu}'),
                            (f'l{s // rack_gpu}',f's{stage_routing[s,d]}'),
                            (f's{stage_routing[s,d]}',f'l{d // rack_gpu}'),
                            (f'l{d // rack_gpu}',f'g{d}'),
                            ]
        return routing
                    
    def gen_ecmp_routing(self,job_flows,fattree_K = None):
        routing = defaultdict(dict)
        def hash_gpu_pair(src_gpu, dst_gpu, spine_num):
            # 创建字节表示（固定顺序）
            data = f"{src_gpu}:{dst_gpu}".encode('utf-8')
            # 计算CRC32并转换为0-rack_gpu范围
            crc_val = zlib.crc32(data) & 0xFFFFFFFF
            return crc_val % spine_num        
        rack_gpu = self.rack_gpu
        # rack_gpu = 64
        for job_idx in range(self.job_num):
            for stage_flow in job_flows[job_idx]:
                for f in stage_flow:
                    s = f.src_gpu
                    d = f.dst_gpu
                    if fattree_K is None:
                        r = hash_gpu_pair(s,d,rack_gpu)
                        routing[(s,d)] = r
                        if s // rack_gpu == d // rack_gpu:
                            f.path = [
                                (f'g{s}',f'l{s // rack_gpu}'),
                                (f'l{d // rack_gpu}',f'g{d}'),
                                ]
                        else:
                            f.path = [
                                (f'g{s}',f'l{s // rack_gpu}'),
                                (f'l{s // rack_gpu}',f's{r}'),
                                (f's{r}',f'l{d // rack_gpu}'),
                                (f'l{d // rack_gpu}',f'g{d}'),
                                ]
                    else:
                        k = fattree_K
                        # r = hash_gpu_pair(s,d,(k//2)**2)
                        acc_gpu = k//2
                        pod_gpu = (k//2) ** 2
                        # routing[(s,d)] = r
                        if s // acc_gpu == d // acc_gpu:
                            f.path = [
                                (f'g{s}',f'acc{s // acc_gpu}'),
                                (f'acc{d // acc_gpu}',f'g{d}'),
                                ]
                        elif s // pod_gpu == d // pod_gpu:
                            r1 = hash_gpu_pair(s,d,(k//2)**2)
                            f.path = [
                                (f'g{s}',f'acc{s // acc_gpu}'),
                                (f'acc{s // acc_gpu}',f'agg{s // acc_gpu}{r1}'),
                                (f'agg{s // acc_gpu}{r1}',f'acc{d // acc_gpu}'),
                                (f'l{d // acc_gpu}',f'g{d}'),
                                ]
                        else:
                            r2 = hash_gpu_pair(s,d,(k//2)**2)
                            routing[(s,d)] = r2
                            f.path = [
                                (f'g{s}',f'acc{s // acc_gpu}'),
                                (f'acc{s // acc_gpu}',f'agg{s // acc_gpu}{r2}'),
                                (f'agg{s // acc_gpu}{r2}',f'core{s // acc_gpu}{r2}{r2}'),
                                (f'core{s // acc_gpu}{r2}{r2}',f'agg{d // acc_gpu}{r2}'),
                                (f'agg{d // acc_gpu}{r2}',f'acc{d // acc_gpu}'),
                                (f'agg{s // acc_gpu}',f'g{d}'),
                                ]
        # print(sorted([routing[(s, d)] for (s, d) in sorted(routing) if s < 64]))
        return routing

    def gen_crux_routing(self,job_flows,fattree_K = None):
        routing = defaultdict(dict)
        rack_gpu = self.rack_gpu
        for job_idx in range(self.job_num):
            for stage_flow in job_flows[job_idx]:
                for f in stage_flow:
                    s = f.src_gpu
                    d = f.dst_gpu
                    routing[(s,d)] = (s + d) % rack_gpu
                    if s // rack_gpu == d // rack_gpu:
                        f.path = [
                            (f'g{s}',f'l{s // rack_gpu}'),
                            (f'l{d // rack_gpu}',f'g{d}'),
                            ]
                    else:
                        f.path = [
                            (f'g{s}',f'l{s // rack_gpu}'),
                            (f'l{s // rack_gpu}',f's{s % rack_gpu}'),
                            (f's{s % rack_gpu}',f'l{d // rack_gpu}'),
                            (f'l{d // rack_gpu}',f'g{d}'),
                            ]
        return routing
    

    def gen_job_flows_for_easy_sim(self,pp_size=12,dp_size=4000, comp_f=10, comp_b=20, latency=0.001):
        job_list = []
        job_flows = []
        # job_gpu_dict = 
        for job_idx, job_name in enumerate(self.job_name_list):
            job_gpu = self.job_gpu_dict[job_name]
            j = Job(job_name, job_gpu)
            single_job_flows = []
            for _ in range(self.iter_num):
                # single_job_flows += j.gen_pp_flows_pp_first(pp_size,comp_f + latency,comp_b + latency)
                single_job_flows += j.gen_pp_flows_dp_first(pp_size,comp_f + latency,comp_b + latency)
                # single_job_flows += j.gen_ring_flows_PP_first(dp_size)
                single_job_flows += j.gen_ring_flows_DP_first(dp_size)
                # single_job_flows += j.gen_hd_dp_flows_PP_first(dp_size)
                # single_job_flows += j.gen_hd_dp_flows_DP_first(dp_size)

            for stage_flow in single_job_flows:
                for f in stage_flow:
                    # print(f.src_gpu, f.dst_gpu)
                    f.src_gpu, f.dst_gpu = self.gpu_mapping[job_name][f.src_gpu], self.gpu_mapping[job_name][f.dst_gpu]
            
            job_list.append(j)
            job_flows.append(single_job_flows)

        # print(len(self.ppf_pairs),len(self.ppb_pairs),len(self.dp_pairs))
        return job_list, job_flows

class Flow:
    g_flow_id = 0
    id_mapping = defaultdict(int)
    def __init__(self, job_name, src_gpu, dst_gpu, vpp_idx, pp_idx, batch_idx, depend_flow_id, flow_size, comp_time):
        self.src_gpu = src_gpu 
        self.dst_gpu = dst_gpu
        self.flow_id = Flow.g_flow_id
        self.bs = batch_idx
        self.depend_id = depend_flow_id
        self.flow_size = flow_size
        self.remain_flow_size = flow_size
        self.launch_time = -1
        self.finish_time = -1
        self.path = []
        self.next_flow = None
        self.comp_time = comp_time
        self.remain_comp_time = comp_time
        Flow.id_mapping[src_gpu, dst_gpu, vpp_idx, pp_idx, batch_idx] = self.flow_id
        Flow.g_flow_id += 1
        self.job_name = job_name

class Job:
    def __init__(self,job_name, job_gpu):
        self.job_gpu = job_gpu
        self.TP = 4
        self.DP = 3
        self.PP = 4
        self.bs = 1
        self.vpp = 1
        assert job_gpu == self.TP * self.PP * self.DP
        self.ppf_pairs = set()
        self.ppb_pairs = set()
        self.dp_pairs = []
        self.job_name = job_name

    def gen_ring_flows_PP_first(self, dp_size):
        all_flows_multi_stages = []
        DP = self.DP
        pp_stage_size = self.job_gpu // self.PP
        self.dp_pairs.append(set())
        for _ in range(2 * DP - 2):
            all_flows = []
            dp_gap = pp_stage_size // DP
            for pp_idx in range(self.job_gpu // pp_stage_size):
                gpu_off = pp_idx * pp_stage_size
                for gpu_idx in range(pp_stage_size):
                    src_gpu, dst_gpu = gpu_off + gpu_idx,gpu_off + (gpu_idx + dp_gap) % pp_stage_size
                    self.dp_pairs[0].add((src_gpu, dst_gpu))
                    f = Flow(self.job_name, src_gpu, dst_gpu,-1,-1,-1,-1,dp_size / DP,-1)
                    all_flows.append(f)
            all_flows_multi_stages.append(all_flows)
        return all_flows_multi_stages
    
    def gen_ring_flows_DP_first(self, dp_size):
        all_flows_multi_stages = []
        DP = self.DP
        self.dp_pairs.append(set())
        for _ in range(2 * DP - 2):
            all_flows = []
            dp_gap = self.job_gpu // DP
            for gpu_idx in range(self.job_gpu):
                src_gpu, dst_gpu = gpu_idx,(gpu_idx + dp_gap) % self.job_gpu
                # print(src_gpu, dst_gpu)
                self.dp_pairs[0].add((src_gpu, dst_gpu))
                f = Flow(self.job_name, src_gpu, dst_gpu,-1,-1,-1,-1,dp_size / (DP),-1)
                all_flows.append(f)
            all_flows_multi_stages.append(all_flows)
        return all_flows_multi_stages
    
    def gen_hd_dp_flows_PP_first(self,dp_size):
        dp_idx_gap = 1 
        TP, PP, DP = self.TP, self.PP, self. DP

        all_flows_multi_stages = []

        def add_dp_flow(DP_start,DP_end,dp_flow, msg_len, dp_pairs):
            gap = (DP_end - DP_start) * TP
            for pp_idx in range(self.PP):
                gpu_off = pp_idx * TP * DP
                for sending_gpu in range(gpu_off + DP_start * TP,gpu_off + (DP_start + 1)*TP):
                    f = Flow(self.job_name,sending_gpu, sending_gpu + gap,-1,-1,-1,-1,msg_len,-1)
                    dp_pairs.add((sending_gpu, sending_gpu+ gap))
                    dp_pairs.add((sending_gpu+ gap, sending_gpu))
                    dp_flow.append(f)
                    f = Flow(self.job_name,sending_gpu + gap,sending_gpu, -1,-1,-1,-1,msg_len,-1)
                    dp_flow.append(f)
                
        while dp_idx_gap < DP:
            used_dp_idx = set() 
            dp_pairs = set()
            all_flows = []
            for dp_sending_idx in range(DP):
                if dp_sending_idx not in used_dp_idx:
                    dp_recving_idx = dp_sending_idx + dp_idx_gap
                    used_dp_idx.add(dp_sending_idx)
                    used_dp_idx.add(dp_recving_idx)
                    add_dp_flow(dp_sending_idx,dp_recving_idx,all_flows, dp_size / (2 ** dp_idx_gap),dp_pairs)
            all_flows_multi_stages.append(all_flows)
            self.dp_pairs.append(dp_pairs)
            dp_idx_gap *= 2

        while dp_idx_gap > 1:
            dp_idx_gap //= 2
            used_dp_idx = set()
            all_flows = []
            for dp_sending_idx in range(DP):
                if dp_sending_idx not in used_dp_idx:
                    dp_recving_idx = dp_sending_idx + dp_idx_gap
                    used_dp_idx.add(dp_sending_idx)
                    used_dp_idx.add(dp_recving_idx)
                    add_dp_flow(dp_recving_idx,dp_sending_idx,all_flows, dp_size / (2 ** dp_idx_gap),set())
            all_flows_multi_stages.append(all_flows)
        return all_flows_multi_stages
    
    def gen_hd_dp_flows_DP_first(self,dp_size):
        dp_idx_gap = 1 
        TP, PP, DP = self.TP, self.PP, self. DP

        all_flows_multi_stages = []

        def add_dp_flow(DP_start,DP_end,dp_flow, msg_len, dp_pairs):
            gap = (DP_end - DP_start) * TP*PP
            for sending_gpu in range(DP_start*TP*PP,(DP_start + 1)*TP*PP):
                f = Flow(self.job_name,sending_gpu, sending_gpu + gap,-1,-1,-1,-1,msg_len,-1)
                dp_pairs.add((sending_gpu, sending_gpu+ gap))
                dp_pairs.add((sending_gpu+ gap, sending_gpu))
                dp_flow.append(f)
                f = Flow(self.job_name,sending_gpu + gap,sending_gpu, -1,-1,-1,-1,msg_len,-1)
                dp_flow.append(f)
                
        while dp_idx_gap < DP:
            used_dp_idx = set() 
            dp_pairs = set()
            all_flows = []
            for dp_sending_idx in range(DP):
                if dp_sending_idx not in used_dp_idx:
                    dp_recving_idx = dp_sending_idx + dp_idx_gap
                    used_dp_idx.add(dp_sending_idx)
                    used_dp_idx.add(dp_recving_idx)
                    add_dp_flow(dp_sending_idx,dp_recving_idx,all_flows, dp_size / (2 ** dp_idx_gap),dp_pairs)
            all_flows_multi_stages.append(all_flows)
            self.dp_pairs.append(dp_pairs)
            dp_idx_gap *= 2

        while dp_idx_gap > 1:
            dp_idx_gap //= 2
            used_dp_idx = set()
            all_flows = []
            for dp_sending_idx in range(DP):
                if dp_sending_idx not in used_dp_idx:
                    dp_recving_idx = dp_sending_idx + dp_idx_gap
                    used_dp_idx.add(dp_sending_idx)
                    used_dp_idx.add(dp_recving_idx)
                    add_dp_flow(dp_recving_idx,dp_sending_idx,all_flows, dp_size / (2 ** dp_idx_gap),set())
            all_flows_multi_stages.append(all_flows)
        return all_flows_multi_stages

    def gen_pp_flows_pp_first(self, pp_size, comp_f, comp_b):
        pp_stage_size = self.job_gpu // self.PP
        job_gpu = self.job_gpu

        '''
        按照流水线顺序生成流,
        流水产生: 
        1. 第一个pp_stage,第一个batch初始流
        2. 第一个pp_stage,产生完第一个batch的流,计算,产生第二个batch,...
        3. 接到流产生下一条。
        '''
        # 1. 第一个pp_stage,第一个batch初始流
        ppf_flows = []
        ppb_flows = []
        q = queue.Queue()
        for src_gpu in range(pp_stage_size):
            dst_gpu = (src_gpu + pp_stage_size) % job_gpu
            self.ppf_pairs.add((src_gpu,dst_gpu))
            f = Flow(self.job_name, src_gpu,dst_gpu,0,0,0,-1,pp_size,comp_f)
            ppf_flows.append(f)
            q.put(f)

        bs = 1
        # 2. 第一个pp_stage,产生完第一个batch的流,计算,产生第二个batch,...
        while bs < self.bs:
            nq = queue.Queue()
            while q.qsize():
                f = q.get()
                nf = Flow(self.job_name, f.src_gpu,f.dst_gpu,0,0,bs,f.flow_id,pp_size,comp_f)
                nq.put(nf)
                f.next_flow = nf
                ppf_flows.append(nf)
            q = nq
            bs += 1
        
        first_fstage = queue.Queue()
        for f in ppf_flows:
            first_fstage.put(f)

        q = first_fstage
        # 前向传播vpp次
        for vpp_idx in range(self.vpp):
            pp_e = self.PP
            pp_s = 1
            if vpp_idx == self.vpp - 1:
                pp_e -= 1
            if vpp_idx > 0:
                pp_s = 0

            for pp_idx in range(pp_s,pp_e):
                nq = queue.Queue()
                while q.qsize():
                    f = q.get()
                    nf_src_gpu = (f.src_gpu + pp_stage_size) % job_gpu
                    nf_dst_gpu = (f.dst_gpu + pp_stage_size) % job_gpu
                    self.ppf_pairs.add((nf_src_gpu,nf_dst_gpu))
                    nf = Flow(self.job_name, nf_src_gpu,nf_dst_gpu,vpp_idx,pp_idx,f.bs,f.flow_id,pp_size,comp_f)
                    nq.put(nf)
                    f.next_flow = nf
                    ppf_flows.append(nf)
                q = nq

        first_bstage = queue.Queue()
        while q.qsize():
            f = q.get()
            nf_src_gpu, nf_dst_gpu = f.dst_gpu, f.src_gpu 
            nf = Flow(self.job_name, nf_src_gpu,nf_dst_gpu,self.vpp - 1,self.PP - 1,f.bs,f.flow_id,pp_size,comp_b)
            self.ppb_pairs.add((nf_src_gpu,nf_dst_gpu))
            f.next_flow = nf
            first_bstage.put(nf)
            ppb_flows.append(nf)

        q = first_bstage
        # 反向传播vpp次
        for vpp_idx in range(self.vpp - 1, -1, -1):
            pp_s = self.PP - 2
            pp_e = -1
            if vpp_idx > 0:
                pp_s += 1
            if vpp_idx == self.vpp -1:
                pp_e += 1
            for pp_idx in range(pp_s, pp_e, -1):
                nq = queue.Queue()
                while q.qsize():
                    f = q.get()
                    nf_src_gpu = (f.src_gpu - pp_stage_size + job_gpu) % job_gpu
                    nf_dst_gpu = (f.dst_gpu - pp_stage_size + job_gpu) % job_gpu
                    self.ppb_pairs.add((nf_src_gpu,nf_dst_gpu))
                    nf = Flow(self.job_name, nf_src_gpu,nf_dst_gpu,vpp_idx,pp_idx,f.bs,f.flow_id,pp_size,comp_b)
                    nq.put(nf)
                    f.next_flow = nf
                    ppb_flows.append(nf)
                q = nq
        return [ppf_flows] + [ppb_flows]

    def gen_pp_flows_dp_first(self, pp_size, comp_f, comp_b):
        dp_size = self.job_gpu // self.DP
        pp_stage_size = dp_size // self.PP
        job_gpu = self.job_gpu

        '''
        按照流水线顺序生成流,
        流水产生: 
        1. 第一个pp_stage,第一个batch初始流
        2. 第一个pp_stage,产生完第一个batch的流,计算,产生第二个batch,...
        3. 接到流产生下一条。
        '''
        # 1. 第一个pp_stage,第一个batch初始流
        ppf_flows = []
        ppb_flows = []
        q = queue.Queue()
        for dp_idx in range(self.DP):
            gpu_off = dp_idx * dp_size
            for src_gpu in range(pp_stage_size):
                dst_gpu = (src_gpu + pp_stage_size) % job_gpu
                # print(gpu_off+dst_gpu)
                self.ppf_pairs.add((src_gpu,dst_gpu))
                f = Flow(self.job_name, gpu_off+src_gpu,(gpu_off+dst_gpu) % job_gpu,0,0,0,-1,pp_size,comp_f)
                ppf_flows.append(f)
                q.put(f)

        bs = 1
        # 2. 第一个pp_stage,产生完第一个batch的流,计算,产生第二个batch,...
        while bs < self.bs:
            nq = queue.Queue()
            while q.qsize():
                f = q.get()
                nf = Flow(self.job_name, f.src_gpu,f.dst_gpu,0,0,bs,f.flow_id,pp_size,comp_f)
                nq.put(nf)
                f.next_flow = nf
                ppf_flows.append(nf)
            q = nq
            bs += 1
        
        first_fstage = queue.Queue()
        for f in ppf_flows:
            first_fstage.put(f)

        q = first_fstage
        # 前向传播vpp次
        for vpp_idx in range(self.vpp):
            pp_e = self.PP
            pp_s = 1
            if vpp_idx == self.vpp - 1:
                pp_e -= 1
            if vpp_idx > 0:
                pp_s = 0

            for pp_idx in range(pp_s,pp_e):
                nq = queue.Queue()
                while q.qsize():
                    f = q.get()
                    nf_src_gpu = (f.src_gpu + pp_stage_size) % job_gpu
                    nf_dst_gpu = (f.dst_gpu + pp_stage_size) % job_gpu
                    self.ppf_pairs.add((nf_src_gpu,nf_dst_gpu))
                    nf = Flow(self.job_name, nf_src_gpu,nf_dst_gpu,vpp_idx,pp_idx,f.bs,f.flow_id,pp_size,comp_f)
                    nq.put(nf)
                    f.next_flow = nf
                    ppf_flows.append(nf)
                q = nq

        first_bstage = queue.Queue()
        while q.qsize():
            f = q.get()
            nf_src_gpu, nf_dst_gpu = f.dst_gpu, f.src_gpu 
            nf = Flow(self.job_name, nf_src_gpu,nf_dst_gpu,self.vpp - 1,self.PP - 1,f.bs,f.flow_id,pp_size,comp_b)
            self.ppb_pairs.add((nf_src_gpu,nf_dst_gpu))
            f.next_flow = nf
            first_bstage.put(nf)
            ppb_flows.append(nf)

        q = first_bstage
        # 反向传播vpp次
        for vpp_idx in range(self.vpp - 1, -1, -1):
            pp_s = self.PP - 2
            pp_e = -1
            if vpp_idx > 0:
                pp_s += 1
            if vpp_idx == self.vpp -1:
                pp_e += 1
            for pp_idx in range(pp_s, pp_e, -1):
                nq = queue.Queue()
                while q.qsize():
                    f = q.get()
                    nf_src_gpu = (f.src_gpu - pp_stage_size + job_gpu) % job_gpu
                    nf_dst_gpu = (f.dst_gpu - pp_stage_size + job_gpu) % job_gpu
                    self.ppb_pairs.add((nf_src_gpu,nf_dst_gpu))
                    nf = Flow(self.job_name, nf_src_gpu,nf_dst_gpu,vpp_idx,pp_idx,f.bs,f.flow_id,pp_size,comp_b)
                    nq.put(nf)
                    f.next_flow = nf
                    ppb_flows.append(nf)
                q = nq
        return [ppf_flows] + [ppb_flows]


if __name__ == "__main__":
    j = Job(1,80)
    f = j.gen_hd_dp_flows_PP_first(1000)
    print([(f.src_gpu,f.dst_gpu) for f in f[0]])
    f = j.gen_ring_flows_PP_first(1000)
    print([(f.src_gpu,f.dst_gpu) for f in f[0]])
    f = j.gen_hd_dp_flows_DP_first(1000)
    print([(f.src_gpu,f.dst_gpu) for f in f[0]])
    f = j.gen_ring_flows_DP_first(1000)
    print([(f.src_gpu,f.dst_gpu) for f in f[0]])