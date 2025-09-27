## 第二章测试用例
### 说明跨机架影响小【先测一个小规模，64卡】
> - test1：64卡单机架
> - test2：64卡跨8个机架【不好再换】
> - 出一组图或者一张图【iteration/bandwidth】
---
### 说明传统的共享方案影响大
> - test3-6:部署1-4个任务，分析其流量竞争；也可以加一下> - 冲突的流量个数。
> - 跑PP+DP拼接在一起或者分开
> - 出一组图或者一张图【iteration/bandwidth】
---

## 第四章测试用例
### baseline
1. crux/ecmp/full-rack
2. 

### 变量
1. ring / hd
2. fattree/spine-leaf
3. 任务规模

### 场景
1. 单任务/多任务
2. trace