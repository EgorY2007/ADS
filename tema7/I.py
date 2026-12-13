def floyd(graph, n):
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if graph[i][k] + graph[k][j] < graph[i][j]:
                    graph[i][j] = graph[i][k] + graph[k][j]
    return graph
    
n, m = map(int, input().split())
dist = [[float('inf')] * n for _ in range(n)]
for i in range(n):
    dist[i][i] = 0

for _ in range(m):
    s, e, l = map(int, input().split())
    s -= 1
    e -= 1
    if l < dist[s][e]:
        dist[s][e] = l
        dist[e][s] = l

dist = floyd(dist, n)

best_ver = 0
best_rast = float('inf')
for i in range(n):
    rast = 0
    for j in range(n):
        if dist[i][j] > rast:
            rast = dist[i][j]
    if rast < best_rast:
        best_rast = rast
        best_ver = i
print(best_ver + 1)
