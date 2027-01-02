# 43 models with a queue

I searched GitHub for Mesa models with a queue, and read how each queue works. The search was for
words like `queue.pop(0)` and `waiting_list`, so it's not a random sample, and there are more
models like these. I only read the code, and didn't run it.

Most agents wait for a free place, or for somebody who is free. Some models need more than that:

| | Models |
| --- | --- |
| The number of places changes during the run | 9 |
| Some give up | 6 |
| Priority | 5 |
| An amount, such as 7.4 kW, and not whole places | 4 |
| A group starts together | 4 |
| A small group waits for more, but not too long | 2 |
| What you take doesn't come back here, such as a bike | 3 |
| Who has a place has to stop, because of a breakdown | 3 |

| Model | Who waits for what | It also needs |
| --- | --- | --- |
| [9059Rohith/Autonomous-AI-Powered-Multi-Agent-Warehouse-Fulfillment-System](https://github.com/9059Rohith/Autonomous-AI-Powered-Multi-Agent-Warehouse-Fulfillment-System) | robots for a charging dock |  |
| [absarmohammed/MAS](https://github.com/absarmohammed/MAS) | patients for a bed in their ward | priority |
| [ACES-EU/emergent-scheduler](https://github.com/ACES-EU/emergent-scheduler) | jobs for a server with enough room | an amount, not whole places |
| [AfzalRaditya/Simulasi-Steam-Support-Refund-Request](https://github.com/AfzalRaditya/Simulasi-Steam-Support-Refund-Request) | tickets for an employee | the number of places changes |
| [akintomiwa/ec4d](https://github.com/akintomiwa/ec4d) | cars for a charger |  |
| [akram-ehab-abdelhakam/Smart-City-Waste-Management](https://github.com/akram-ehab-abdelhakam/Smart-City-Waste-Management) | trucks for a landfill |  |
| [Akrem-Alamine/PojetICE5SMA](https://github.com/Akrem-Alamine/PojetICE5SMA) | packages for a sorting robot |  |
| [alexander-tashkinov/taxi-mas](https://github.com/alexander-tashkinov/taxi-mas) | customers for a taxi | some give up |
| [alvarogonmar/polling-station-simulation](https://github.com/alvarogonmar/polling-station-simulation) | voters for a poll worker, and then a ballot box | some give up, the number of places changes, who has a place has to stop |
| [amaanshaik-codes/qcomsim](https://github.com/amaanshaik-codes/qcomsim) | orders for somebody who picks them | the number of places changes |
| [asaadkhaja99/pc5253-traffic-simulation](https://github.com/asaadkhaja99/pc5253-traffic-simulation) | vehicles for room on a road |  |
| [barisgudul/EVCharge-MAS](https://github.com/barisgudul/EVCharge-MAS) | cars for a charger | the number of places changes, who has a place has to stop |
| [bxavace/abm-bss-apc](https://github.com/bxavace/abm-bss-apc) | passengers for a shuttle | a group starts together |
| [davidandw190/mas-space-mining-colony](https://github.com/davidandw190/mas-space-mining-colony) | loads for a processing station |  |
| [Eduartico/ModSim](https://github.com/Eduartico/ModSim) | cars for a parking spot of a certain kind | the number of places changes |
| [EmilWajda/agent-based-simulation-of-supermarket-queues](https://github.com/EmilWajda/agent-based-simulation-of-supermarket-queues) | customers for a cashier |  |
| [estebanstack/Lab-Simulacion-Mesa](https://github.com/estebanstack/Lab-Simulacion-Mesa) | tasks for a server |  |
| [farhannn69/Multi-Agent-Retail-Supply-Chain-ABM](https://github.com/farhannn69/Multi-Agent-Retail-Supply-Chain-ABM) | orders for a supplier | an amount, not whole places |
| [GHO632/Agent-Based-Offshore-Supply-Chain-Model](https://github.com/GHO632/Agent-Based-Offshore-Supply-Chain-Model) | orders for turbines | an amount, not whole places, what you take doesn't come back here |
| [GrecoLucas/MS](https://github.com/GrecoLucas/MS) | riders for a bike | some give up, the number of places changes, what you take doesn't come back here |
| [Harshad2321/LabFlow](https://github.com/Harshad2321/LabFlow) | samples for an analyzer | a group starts together, a small group waits for more |
| [jihegao/simulation-skills](https://github.com/jihegao/simulation-skills) | carts for an operator | the number of places changes |
| [Karlocc86/challenge-multiagent-modelation](https://github.com/Karlocc86/challenge-multiagent-modelation) | voters for a polling station | priority, the number of places changes |
| [KycokOvcharki01/Learning](https://github.com/KycokOvcharki01/Learning) | orders for a kitchen |  |
| [Leonardo-Minotti/WarehouseManagementAB](https://github.com/Leonardo-Minotti/WarehouseManagementAB) | orders for a loading dock |  |
| [MarcSuarez/PP-An-lisis-Cola-M-M-1-K-Inf](https://github.com/MarcSuarez/PP-An-lisis-Cola-M-M-1-K-Inf) | customers for a server |  |
| [maullanailhammm/PSD-Dashboard](https://github.com/maullanailhammm/PSD-Dashboard) | customers for a cashier | some give up, the number of places changes, who has a place has to stop |
| [Max-FAU/abm_electric_vehicles](https://github.com/Max-FAU/abm_electric_vehicles) | cars for enough power | an amount, not whole places |
| [Mayenmein/intersection_traffic_system](https://github.com/Mayenmein/intersection_traffic_system) | vehicles for an intersection | priority |
| [MechaKaradi/EarthquakeABM](https://github.com/MechaKaradi/EarthquakeABM) | calls for a doctor | priority |
| [mednche/police-deployment-optimisation](https://github.com/mednche/police-deployment-optimisation) | incidents for the nearest police car |  |
| [NguyenIslandBoy/ev-digital-twin](https://github.com/NguyenIslandBoy/ev-digital-twin) | cars for a charger |  |
| [perdiDev/tugas-abm-mesa](https://github.com/perdiDev/tugas-abm-mesa) | tasks for a worker |  |
| [Perseus1993/metro](https://github.com/Perseus1993/metro) | passengers for a gate or an elevator | a group starts together, a small group waits for more |
| [przemerb/evse-bss-wroclaw](https://github.com/przemerb/evse-bss-wroclaw) | cars for a charger, or for a charged battery | some give up, what you take doesn't come back here |
| [rddelosreyes/abm-emergency-department](https://github.com/rddelosreyes/abm-emergency-department) | patients for a bed | priority |
| [robertert/AirportTaxiSimulation](https://github.com/robertert/AirportTaxiSimulation) | planes for a runway |  |
| [rokko3/Primer-Parcial](https://github.com/rokko3/Primer-Parcial) | packets for room in the next node |  |
| [RominaFdo/Bus-Ticket-Digitization](https://github.com/RominaFdo/Bus-Ticket-Digitization) | passengers for a ticket | some give up |
| [seijispieker/Airplane-Boarding-Model](https://github.com/seijispieker/Airplane-Boarding-Model) | passengers for the entrance of a plane |  |
| [tadamaen/DSA3101-Group-Project-Group-3](https://github.com/tadamaen/DSA3101-Group-Project-Group-3) | visitors for a ride | a group starts together |
| [thuanbui1309/multi-robot](https://github.com/thuanbui1309/multi-robot) | vehicles for a charging station |  |
| [w3rr0/SSD](https://github.com/w3rr0/SSD) | robots for a picking station |  |
