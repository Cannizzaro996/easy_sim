# 每一行8个元素为一个机架，每个机架固定8台server，每台server固定8卡（GPU）。
# 每个元素代表一台server，元素的值为 job_id，-1 代表该server空闲。
def make_test(seq, n):
    return [x if x <= n else -1 for x in seq]

# test1: 8个1，单机架8台server全被job1占用
test1 = [1] * 6

# test2: 8组[1,-1,-1,-1,-1,-1,-1,-1]，每组为一个机架，只有第一个server被job1占用，其余空闲
test2 = []
for _ in range(6):
    test2 += [1, -1, -1, -1, -1, -1]

# test3-6: 原有测试用例，部署1-4个任务
# test_raw=[    
#     1,1,1,1, 1,1,
#     2,2,2,2, 2,2,
#     3,3,3,3, 3,3,
#     1,1,2,2, 3,3,
# ]

test_raw=[    
    1,1,1,1,1,1,
    2,2,2,2,2,2,
    3,3,3,3,3,3,
    1,1,2,2,3,3
]

test3 = make_test(test_raw, 1)
test4 = make_test(test_raw, 2)
test5 = make_test(test_raw, 3)
# test6 = make_test(test_raw, 4)
# 输出所有测试用例
# for i, test in enumerate([test1, test2, test3, test4, test5, test6], 1):
#     print(f"test{i}: {test}")

test7 = [1] * 4  # 4个机架，每个机架8台server，全被job1占用
test8 = [1,-1,-1,-1,-1,-1,-1,-1,-1] * 4  # 4个机架，每个机架8台server，全被job1占用