# Smart Container Loading System Architecture

## Runtime Shape

- `frontend`: Next.js 15, React 19, TypeScript, TailwindCSS, Zustand, react-query, react-hook-form, shadcn-style local UI primitives, Three.js/react-three-fiber/drei.
- `backend`: FastAPI, Pydantic, SQLAlchemy, PostgreSQL in Docker, Redis service, OR-Tools and NumPy based packing algorithm.
- `docker`: Compose stack for frontend, backend, PostgreSQL, and Redis.

## Business Flow

1. Operator creates a packing job and uploads Excel cargo rows.
2. Backend normalizes SKU, dimensions, weight, quantity, rotation, stacking, and priority.
3. `/api/packing/generate` expands cargo quantity into physical instances and runs FFD extreme-point 3D bin packing.
4. The UI renders placements in a 3D container and lets operators drag boxes on the loading floor.
5. Manual moves are sent to `/api/packing/{id}/update`; the backend rejects collisions, overflow, and unsupported stacking.
6. Operators export Excel/PDF loading lists for warehouse execution.

## Algorithm Notes

The MVP algorithm is intentionally explainable for logistics operators: First Fit Decreasing with extreme-point candidates, OR-Tools feasibility precheck, rotation enumeration, payload guard, AABB collision checks, and minimum support ratio for stacked cargo.

Reserved extension points:

- Genetic search for order/orientation optimization.
- Simulated annealing for local layout improvements.
- Multi-container split optimization.
- Warehouse rules such as dangerous goods separation and route-stop unloading order.
