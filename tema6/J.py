n, m = map(int, input().split())
a = []
for _ in range(m):
    u, v = map(int, input().split())
    a.append((u, v))
    
per = list(map(int, input().split()))

pos = [0] * (n + 1)
for i in range(n):
    pos[per[i]] = i


for u, v in a:
    if pos[u] > pos[v]:
        print('NO')
        break
else:
    print('YES')
