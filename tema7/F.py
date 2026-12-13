def floyd(graph, n):
    dist = [[float('inf')] * n for _ in range(n)]

    for i in range(n):
        for j in range(n):
            if graph[i][j] != -1:
                dist[i][j] = graph[i][j]
                
    for k in range(n):
        for i in range(n):
            for j in range(n):
                dist[i][j] = min(dist[i][j], dist[i][k] + dist[k][j])
    return dist
    
n, s, f = map(int, input().split())
a = [[int(i) for i in input().split()]for i in range(n)]

s -= 1
f -= 1

dist = floyd(a,n)
if dist[s][f] != float('inf'):
    print(dist[s][f])
else:
    print(-1)
