# Development environment

## SUMO

https://eclipse.dev/sumo/

### Install SUMO in WSL2

```bash
sudo add-apt-repository ppa:sumo/stable
sudo apt-get update
sudo apt-get install sumo sumo-tools sumo-doc
echo 'export SUMO_HOME="/usr/share/sumo"' >> ~/.bashrc
source ~/.bashrc

# Windows 11: WSLg is built in, so running sumo-gui or netedit from the WSL terminal will automatically open the Linux GUI window right on your Windows desktop
sumo-gui
netedit

```

### Set up a Docker Compose configuration for SUMO in WSL2
To run SUMO in WSL2 using Docker Compose, use the official ghcr.io/eclipse-sumo/sumo:latest image. The configuration below sets up volume mounts for your simulation files and forwards the WSLg display sockets so you can run both headless simulations and graphical tools (sumo-gui, netedit) directly on your Windows desktop.

docker-compose.yaml
```yaml
services:
  sumo:
    image: ghcr.io/eclipse-sumo/sumo:latest
    container_name: sumo-sim
    working_dir: /projects
    # Keep the container alive in detached mode so you can exec into it anytime
    command: tail -f /dev/null
    restart: unless-stopped
    environment:
      - DISPLAY=${DISPLAY}
      - WAYLAND_DISPLAY=${WAYLAND_DISPLAY}
      - XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR}
      - PULSE_SERVER=${PULSE_SERVER}
    volumes:
      # Mount your local simulation files
      - ./projects:/projects
      # Mount WSLg sockets for GUI forwarding (Windows 11)
      - /tmp/.X11-unix:/tmp/.X11-unix:rw
      - /mnt/wslg:/mnt/wslg:rw
    # Expose TraCI port if connecting external Python scripts from the host
    ports:
      - "8813:8813"

```

Project structure:
```
~/sumo-workspace/
├── docker-compose.yml
└── projects/          # Put your .sumocfg, .net.xml, and .rou.xml files here
```

How to use it
```bash
docker compose up -d

# Run a headless simulation
docker compose exec sumo sumo -c /projects/your_sim.sumocfg

# Launch the GUI (sumo-gui or netedit):
docker compose exec sumo sumo-gui -c /projects/your_sim.sumocfg

# Open an interactive shell inside the container (useful for running SUMO's built-in Python tools like randomTrips.py):
docker compose exec sumo bash

```

### Install the Python dependencies (traci, sumolib) for scripting simulations

```bash
cd ~/sumo-workspace
python3 -m venv .venv
source .venv/bin/activate

# pip install --upgrade pip
uv pip install traci sumolib

```

### Connecting Your WSL2 Script to the Docker Container

When SUMO runs inside Docker and your Python script runs on WSL2, use traci.init() to connect to the exposed 8813 port instead of traci.start() (which looks for a local SUMO binary):
1. Start SUMO in server mode inside your container:
```bash
docker compose exec sumo sumo -c /projects/your_sim.sumocfg --remote-port 8813
```

2. Connect from your WSL2 Python script:
```python
import traci

traci.init(port=8813, host="localhost")

while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()

traci.close()
```

### Walk through a quick test simulation to verify your setup

1. Create the Simulation Files

Inside `~/sumo-workspace/projects`,` create three small XML files to define a 500-meter single-lane road and one vehicle.
1.1. hello.nod.xml (Nodes)
```xml
<nodes>
    <node id="1" x="-250.0" y="0.0" />
    <node id="2" x="+250.0" y="0.0" />
</nodes>
```

1.2. hello.edg.xml (Edges)
```xml
<edges>
    <edge id="1to2" from="1" to="2" />
</edges>
```

1.3. hello.rou.xml (Vehicle Route)
```xml
<routes>
    <vType id="car" accel="0.8" decel="4.5" sigma="0.5" length="5" minGap="2.5" maxSpeed="16.67" guiShape="passenger"/>
    <route id="route0" edges="1to2"/>
    <vehicle id="veh0" type="car" route="route0" depart="0" color="1,0,0"/>
</routes>
```

1.4. hello.sumocfg (Configuration)
```xml
<configuration>
    <input>
        <net-file value="hello.net.xml"/>
        <route-files value="hello.rou.xml"/>
    </input>
    <time>
        <begin value="0"/>
        <end value="100"/>
    </time>
</configuration>
```

2. Compile the Road Network

Use `netconvert` inside your running container to compile the nodes and edges into `hello.net.xml`:
```bash
cd ~/sumo-workspace
docker compose exec sumo netconvert --node-files=/projects/hello.nod.xml --edge-files=/projects/hello.edg.xml --output-file=/projects/hello.net.xml
```

3. Test 1: Verify WSLg GUI Forwarding (sumo-gui)
Launch `sumo-gui` from inside the container to verify that the window appears on your Windows desktop:
```bash
docker compose exec sumo sumo-gui -c /projects/hello.sumocfg
```
• What to check: A SUMO GUI window should open on Windows. Click the green Play button in the top toolbar to watch the red car drive across the road. Close the window when finished.

4. Test 2: Verify Python traci Over Port 8813
Next, test controlling the simulation from your WSL2 Python virtual environment.

4.1. Create `~/sumo-workspace/test_traci.py`:
```python
import traci

traci.init(port=8813, host="localhost")
print("Connected to SUMO!")

step = 0
while traci.simulation.getMinExpectedNumber() > 0:
    traci.simulationStep()
    if "veh0" in traci.vehicle.getIDList():
        pos = traci.vehicle.getPosition("veh0")
        speed = traci.vehicle.getSpeed("veh0")
        print(f"Step {step:02d} | Position: {pos[0]:.1f}m | Speed: {speed:.2f} m/s")
    step += 1

traci.close()
print("Simulation finished cleanly.")
``

4.2. Start SUMO in server mode (Terminal 1):
```bash
docker compose exec sumo sumo -c /projects/hello.sumocfg --remote-port 8813
```
(Tip: Swap sumo with sumo-gui here if you want to watch the Python script step through the simulation visually—just click Play in the GUI once Python connects.)

4.3. Run your Python script (Terminal 2):
```bash
cd ~/sumo-workspace
source .venv/bin/activate
python test_traci.py
```
• What to check: You should see step-by-step position and speed logs print in your WSL2 terminal until the vehicle finishes its route at around step 35.
If you're ready to move on to real projects, I can help you:
Import a real-world street map from OpenStreetMap using SUMO's osmWebWizard.pyGenerate realistic random traffic demand using randomTrips.pySet up libsumo inside the container for faster, socket-free Python execution


