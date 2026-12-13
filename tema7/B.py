import heapq

def dijkstra(graph, start):
    INF = 2009000999
    n = len(graph)
    dist = [INF] * n
    dist[start] = 0

    pq = [(0, start)]

    while pq:
        cur_dist, cur_vertex = heapq.heappop(pq)

        if dist[cur_vertex] < cur_dist:
            continue

        for neighbor, weight in graph[cur_vertex]:
            d = cur_dist + weight
            if d < dist[neighbor]:
                dist[neighbor] = d
                heapq.heappush(pq, (d, neighbor))
    return dist

num =int(input())
out_lines = []

for _ in range(num):
    n, m = map(int, input().split())

    graph = [[] for _ in range(n)]
    for _ in range(m):
        u, v, w = map(int, input().split())
        graph[u].append((v, w))
        graph[v].append((u, w))

    start = int(input())
    
    dist = dijkstra(graph, start)
    out_lines.append(" ".join(map(str, dist)))

print("\n".join(out_lines))
