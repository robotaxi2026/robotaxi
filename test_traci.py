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