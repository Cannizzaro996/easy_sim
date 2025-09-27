from collections import defaultdict
import collections
import random
import time
import numpy as np
import math

class HopcroftKarp:
    """
    Hopcroft-Karp算法实现二分图最大匹配
    """
    def __init__(self, cluster_gpu, rack_gpu, concurrent_flows):
        
        self.cluster_gpu = cluster_gpu 
        self.rack_num = math.ceil(cluster_gpu / rack_gpu) 
        self.rack_gpu = rack_gpu
        rack_num = self.rack_num
        self.concurrent_flows = concurrent_flows 
        self.routing = {f:-1 for f in concurrent_flows}
        self.rack_pair_flows = defaultdict(set)
        self.edges = np.zeros((rack_num,rack_num),dtype = np.int32) #记录gpu之间的通信关系
        self.graph = defaultdict(set)
        self.target_spine = 0
        
        # 初始化匹配关系
        self.matching_left = {u: None for u in range(rack_num)}    # 左->右匹配
        self.matching_right = {v: None for v in range(rack_num)}   # 右->左匹配
        # BFS距离层级数组
        self.distance = {}
        self.add_edges()

    def add_edges(self):
        rack_gpu = self.rack_gpu
        for flow in self.concurrent_flows:
            src_gpu, dst_gpu = flow
            src_rack, dst_rack = src_gpu // rack_gpu, dst_gpu // rack_gpu
            self.graph[src_rack].add(dst_rack)
            self.edges[src_rack][dst_rack] += 1
            self.rack_pair_flows[(src_rack, dst_rack)].add((src_gpu, dst_gpu))

    def bfs(self):
        """
        广度优先搜索构建分层图
        返回值：是否找到增广路径
        """
        queue = collections.deque()
        INF = float('inf')
        rack_num = self.rack_num

        # 初始化所有左侧节点的距离
        for u in range(rack_num):
            if self.matching_left[u] is None:  # 未匹配的左节点作为起点
                self.distance[u] = 0
                queue.append(u)
            else:
                self.distance[u] = INF  # 已匹配的左节点初始化为无穷
    
        # 初始化BFS终点距离
        self.distance[None] = INF  # 虚拟终点
        
        while queue:
            u = queue.popleft()
            # 只探索距离未达到终点的节点
            if self.distance[u] < self.distance[None]:
                for v in self.graph[u]:
                    # 获取当前右侧节点匹配的左侧节点
                    next_u = self.matching_right.get(v, None)
                    # 如果下一个节点未访问过，则更新其距离
                    if self.distance.get(next_u, INF) == INF:
                        self.distance[next_u] = self.distance[u] + 1
                        queue.append(next_u)
        
        # 判断是否找到增广路径
        return self.distance[None] != INF

    def dfs(self, u):
        """
        深度优先搜索寻找增广路径
        :param u: 当前左侧节点
        :return: 是否找到增广路径
        """
        if u is None:
            return True  # 到达虚拟终点，找到增广路径
            
        for v in self.graph[u]:
            # 获取该右节点当前匹配的左侧节点
            next_u = self.matching_right.get(v, None)
            # 检查层级关系是否满足
            if self.distance.get(next_u, float('inf')) == self.distance[u] + 1:
                if self.dfs(next_u):  # 递归探索
                    # 成功找到增广路径，更新匹配关系
                    self.matching_right[v] = u
                    self.matching_left[u] = v
                    return True
                    
        # 所有邻居探索失败，标记当前节点无增广路径
        self.distance[u] = float('inf')
        return False

    def run(self):
        rack_num = self.rack_num
        while np.sum(self.edges) > 0:
            self.matching_left = {u: None for u in range(rack_num)}    # 左->右匹配
            self.matching_right = {v: None for v in range(rack_num)}  # 右->左匹配
            while self.bfs():
                for u in range(rack_num):
                    # 尝试从未匹配的左节点开始寻找增广路径
                    if self.matching_left[u] is None:
                        self.dfs(u)
            self.alloc_spine_remove_egdes()
        return self.routing
    
    def alloc_spine_remove_egdes(self):
        for u, v in self.matching_left.items():
            if v == None:
                continue
            src_gpu, dst_gpu = self.rack_pair_flows[(u,v)].pop()
            self.routing[(src_gpu, dst_gpu)] = self.target_spine
            self.edges[(u,v)] -= 1
            if self.edges[(u,v)] == 0:
                self.graph[u].discard(v)
        self.target_spine += 1

# 测试用例
def main():
    # cluster_gpu = 1024
    # rack_gpu = 32
    # concurrent_flows = gen_flows(cluster_gpu)
    # concurrent_flows = gen_ppf_flows(cluster_gpu)
    # concurrent_flows = gen_ppb_flows(cluster_gpu)
    # concurrent_flows = gen_dp_flows(cluster_gpu)
    # concurrent_flows = gen_dp_flows_dp_first(cluster_gpu,8)
    # start_time = time.time()
    # hk = HopcroftKarp(cluster_gpu,rack_gpu,concurrent_flows)
    # hk.run()
    # check_routing(concurrent_flows,hk.routing,rack_gpu)
    # elapsed = time.time() - start_time
    
    # print(f"\n计算耗时: {elapsed:.6f}秒")
    pass

if __name__ == "__main__":
    main()