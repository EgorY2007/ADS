import heapq

def dijkstra(graph, start):
    n = len(graph)
    dist = [float('inf')] * n
    dist[start] = 0
    pq = [(0, start)]
    while pq:
        cur_dist, u = heapq.heappop(pq)
        if dist[u] < cur_dist:
            continue
        for v, w in graph[u]:
            d = cur_dist + w
            if d < dist[v]:
                dist[v] = d
                heapq.heappush(pq, (d, v))
    return dist

n = int(input())
benz = list(map(int, input().split()))
m = int(input())

graph = [[] for _ in range(n)]
for _ in range(m):
    u, v = map(int, input().split())
    u -= 1
    v -= 1
    graph[u].append((v, benz[u]))
    graph[v].append((u, benz[v]))

dist = dijkstra(graph, 0)

if dist[n - 1] == float('inf'):
    print(-1)
else:
    print(dist[n - 1])
