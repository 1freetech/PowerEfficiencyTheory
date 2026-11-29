"""Power Efficiency Theory Simulator 21.0

Combines the V7 quick interface and noise overlay with the V18 research engine.
Quick mode is the default; --advanced opens the full research interface.
Lag and optional recurring contractions affect projection years only;
observed benchmark values and unlagged PEI are never adjusted.
Contraction parameters are illustrative scenario assumptions, not forecasts.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path


GUI_IMPORT_ERROR: str | None = None
try:
    import tkinter as tk
    from tkinter import messagebox, filedialog

    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter

    GUI_AVAILABLE = True
except Exception as exc:  # pragma: no cover - environment dependent
    GUI_AVAILABLE = False
    GUI_IMPORT_ERROR = f"{type(exc).__name__}: {exc}"
    tk = None
    messagebox = None
    FigureCanvasTkAgg = None
    Figure = None
    FuncFormatter = None


# Local data snapshot; no external execution or network dependency.
LEXICON_SOURCE = "https://github.com/1freetech/Lexicon/blob/a5625040ceb13ed5ca7b9c5f25c00c6f41d708a7/lexicon19.py"
PEI_LEXICON_SOURCE = "https://github.com/1freetech/Lexicon/blob/28ddaa2f540bc0148be141f8dcd53ddac793b3f1/pei_definitions.json"
PEI_DEFINITIONS = {
    "Power Efficiency Theory (PEI)": "Model linking computational growth and energy-efficiency gains to theoretical value.",
    "Start value (V₀)": "Dollar anchor for the modeled value.",
    "Power growth (p)": "Annual computational growth (hashrate for Bitcoin), not electrical wattage.",
    "Efficiency improvement (e)": "Annual reduction in energy per hash (J/TH); lower is better.",
    "Initial lag (L₀)": "Assumed starting discrepancy between theoretical relative price and market recognition, reflecting contractions, uncertainty and known unknowns; 50% reference scenario.",
    "Lag decay (d)": "Assumed annual proportional reduction of remaining lag as Bitcoin matures, adoption expands and markets recognize modeled value; 10% reference scenario, not ten percentage points.",
    "First forecast year": "Year initial lag begins; earlier modeled years are unadjusted.",
    "Start / end year": "Model base year and final year.",
    "Shock interval": "Years between optional economic contractions.",
    "First shock": "Initial contraction-year value reduction; zero disables shocks.",
    "Shock decay": "Proportional reduction in shock severity per subsequent event.",
    "Power multiplier": "Cumulative computational growth: (1+p)ᵗ.",
    "Efficiency multiplier": "Cumulative inverse energy intensity: (1−e)⁻ᵗ.",
    "Combined PEI multiplier": "Power multiplier × efficiency multiplier.",
    "Growth ratio": "Annual PEI multiplier: (1+p)/(1−e).",
    "Unlagged PEI value": "Starting value × combined PEI multiplier.",
    "Lag factor": "Recognized fraction: 1−L₀(1−d)ᵗ; t is years since lag begins.",
    "Shock factor": "Remaining value fraction during a contraction year; 1 otherwise.",
    "Adjusted PEI value": "Unlagged value × lag factor × shock factor.",
    "Lag / shock gap": "Unlagged value minus adjusted value.",
    "Monte Carlo paths": "Simulated scenarios; pathwise mode compounds uncertainty.",
    "V7 noise sensitivity": "Independent random perturbations around each modeled year.",
    "P10 / P50 / P90": "10th, median and 90th percentiles of simulated outcomes.",
    "Observed benchmark": "Optional real-world dollar observation and year; comparison only.",
    "Benchmark gap": "Adjusted modeled value minus observed benchmark.",
    "Scenario cases": "Base, conservative and accelerated assumptions, not probabilities.",
    "Network regime proxy": "Directional difficulty, fee and energy-cost model, not miner P&L.",
    "Difficulty growth": "Annual increase in modeled mining difficulty.",
    "Fee pressure": "Annual modeled change in fee contribution.",
    "Energy-price pressure": "Energy cost assumption that suppresses the network proxy.",
    "Resilience score": "Directional ratio of growth and fee gains to difficulty and cost pressures.",
    "Physical price (V₀)": "Minimum observed market price within a declared, complete 48-month selection window; anchors PEI-4. A one-year low alone does not qualify.",
    "Physical price function": "Pphysical,4(W) = min P(t) for t in W; selects the lowest observation under a declared price convention.",
    "Relative price (R(t), V(t))": "Model-implied price obtained by scaling physical price by computational and efficiency progression; not an observed price.",
    "Actual price (A(t))": "Observed market price at the specified observation date.",
    "Valuation divergence (D₄)": "100 × [A(t₁) − R₄]/R₄; positive above modeled relative price, negative below, zero at parity. Requires positive R₄.",
    "Four-year relative price (R₄)": "Physical price × C₄ × E₄; model-implied currency per coin after 48 calendar months.",
    "Observation window (W)": "Declared complete 48-month market-price selection interval [a, a + 48 months); independent of the progression interval.",
    "Window start (a)": "Inclusive first boundary of the price-selection window; the ending boundary is exclusive.",
    "Market price function (P(t))": "Observed market price at time t, using a consistent currency, venue and observation convention.",
    "Minimum (min)": "Operation selecting the lowest observed value in the declared window.",
    "Membership (∈)": "Mathematical symbol meaning an observation belongs to a set or window.",
    "Four-year designation (4)": "Subscript indicating the standardized 48-calendar-month measurement.",
    "Computational throughput function (H)": "Computational output per second at a specified date; Bitcoin network hashrate in consistent units such as EH/s.",
    "Energy cost function (J)": "Energy required per unit of computation at a specified date; Bitcoin J/TH, not a monetary energy price.",
    "Initial observation date (t₀)": "Date of the selected minimum market-price observation.",
    "Final observation date (t₁)": "Date exactly 48 calendar months after t₀, using the published leap-day convention.",
    "Initial hashrate H(t₀)": "Network hashrate measured at the physical-price date.",
    "Final hashrate H(t₁)": "Network hashrate measured at the final observation date.",
    "Initial energy cost J(t₀)": "Energy per terahash measured at the physical-price date.",
    "Final energy cost J(t₁)": "Energy per terahash measured at the final observation date.",
    "Computational power progression (C₄)": "H(t₁)/H(t₀); dimensionless four-year throughput multiplier.",
    "Energy-efficiency progression (E₄)": "J(t₀)/J(t₁); dimensionless four-year efficiency multiplier.",
    "Compounded Power Efficiency Index (PEI₄)": "C₄ × E₄; dimensionless combined progression, multiplied by physical price to derive R₄.",
    "Four-year interval standard (PEI-4)": "Exactly 48 calendar months from t₀ to t₁; not necessarily aligned with a Bitcoin halving.",
    "Elapsed time (t)": "Years elapsed from the physical-price date; t = 4 for PEI-4.",
    "Annual throughput growth (rₚ)": "Annual proportional computational throughput growth, expressed as a decimal.",
    "Annual energy-intensity reduction (rⱼ)": "Annual proportional decline in energy per unit computation, expressed as a decimal.",
    "Foundational PEI equation": "V(t) = V₀ × (1 + rₚ)^t / (1 − rⱼ)^t; constant rates or equivalent endpoint compound rates.",
    "Expanded four-year equation": "R₄ = Pphysical,4(W) × H(t₁)/H(t₀) × J(t₀)/J(t₁).",
    "Remaining lag L(a)": "L₀(1 − d)^a; assumed proportional market-recognition discrepancy after a projection years.",
    "Projection age (a)": "Elapsed years since the first projection year; distinct from foundational elapsed time t and the observation-window start a.",
    "Recognition multiplier F(a)": "1 − L₀(1 − d)^a; equals 1 before the first projection year.",
    "Lag-adjusted relative price Rlag(t)": "Unadjusted theoretical relative price R(t) × F(a); applies only to projections.",
    "Percentage conversion (100)": "Multiplier converting a proportional difference into a percentage.",
    "Supplementary PEI reading": "Measurement before the final standardized observation occurs; not a completed PEI-4 result.",
    "Price observation convention": "Declared market-price source, venue, currency and sampling convention used consistently across observations.",
    "Comparable endpoint measurements": "Use consistent hashrate estimators, units and energy-efficiency measurement conventions at t₀ and t₁.",
    "Parity": "Actual price equals modeled relative price; valuation divergence is zero."
}
MINING_LEXICON = {
    "friedcat": "Jiang Xinyu, known by his pseudonym ;'Friedcat,' was a Chinese prodigy who entered the University of Science and Technology of China at 15 and later pursued a Ph.D. in computer science. In 2012, he founded a startup that developed one of the earliest ASIC mining machines, significantly advancing Bitcoin mining technology. By 2013, his company controlled approximately 20 percent of the Bitcoin network's hash rate, distributing substantial profits to shareholders. However, in 2014, facing financial difficulties and personal challenges, Jiang disappeared without a trace, leaving his fate and the circumstances of his disappearance a mystery.",
    "canaan": "Canaan Mining is a pioneering company in the cryptocurrency mining industry, renowned for developing high-performance ASIC (Application-Specific Integrated Circuit) mining hardware. Established in 2013 and headquartered in China, Canaan introduced the first-ever industrial-grade ASIC miner machine, revolutionizing Bitcoin mining by significantly improving efficiency and scaling mining operations. The company’s flagship product line, the AvalonMiner series, continues to set benchmarks in mining technology, with a focus on energy efficiency and advanced chip design. Canaan has played a critical role in advancing Bitcoin mining infrastructure and remains a major competitor in the ASIC mining hardware market",
    "pplns": "Pay-Per-Last-N-Shares (PPLNS) Mining Pools PPLNS pools reward miners based on their contributions to the last N shares submitted before a block is found. This method encourages long-term participation, as miners who leave the pool frequently may not get fully rewarded. The payout depends on both the miner's shares and the pool's luck in finding blocks. Unlike PPS, PPLNS spreads risk and offers lower fees but introduces variability in earnings.",
    "pps": "Proportional Mining Pools In proportional mining pools, miners are rewarded based on the number of shares they contribute during a mining round. Once a block is found, the rewards are divided proportionally among miners based on their submitted shares. This model is straightforward but can be unpredictable, as payouts depend on how frequently blocks are discovered. Miners with higher computational power often benefit the most in this setup.",
    "solo mining": "Solo mining is the act of mining for bitcoin without a 3rd party payout. Solo pools allow individual miners to mine blocks without splitting rewards with other participants. Each miner works independently within the pool but shares infrastructure and technical support provided by the operator. Rewards are less frequent but larger when a block is successfully mined. Solo pools are best suited for miners with significant hashpower or those seeking to avoid pooled reward distribution.",
    "mempool": "mempool (short for memory pool) is a temporary storage area within a Bitcoin node where unconfirmed transactions await inclusion in a block by miners. Each node maintains its own mempool, and the size or capacity can vary depending on the node's configuration and available resources. Transactions with higher fees are prioritized in the mempool, as miners are incentivized to maximize their earnings by including these in the next block. During times of network congestion, mempool sizes can grow significantly, potentially leading to delayed confirmations and higher transaction fees",
    "ups": "Uninterruptible Power Supply (UPS) in Bitcoin mining refers to a backup power system designed to provide continuous electricity to mining rigs during power outages or voltage fluctuations. It ensures mining operations remain stable, safeguarding against sudden shutdowns that could damage equipment or interrupt mining processes.",
    "dualband": "A dual-band router is a type of wireless router that transmits data over two frequency bands: the 2.4 GHz and 5 GHz bands. The 2.4 GHz band offers a longer range but lower speeds, which can be beneficial in larger spaces with potential obstacles. In contrast, the 5 GHz band provides faster speeds with a shorter range, making it suitable for high-bandwidth activities, such as streaming or online gaming, in closer proximity. Dual-band routers offer flexibility by allowing devices to connect to the optimal band based on their needs, reducing network congestion and enhancing overall performance.",
    "bandwidth": "Bandwidth in a Bitcoin mining data center refers to the data transfer capacity of the network connection, measured in Mbps (megabits per second) or Gbps (gigabits per second). Adequate bandwidth ensures that each miner can communicate quickly and consistently with the Bitcoin network, syncing with the latest block information. High bandwidth is especially crucial in large-scale mining facilities, where hundreds or thousands of machines need a stable, low-latency connection to avoid delays. Insufficient bandwidth can lead to lag in data transmission, increasing the risk of missed opportunities in validating blocks and reducing potential rewards.",
    "ghz": "In Bitcoin mining, frequency, measured in gigahertz (GHz), refers to the operating speed of ASIC (Application-Specific Integrated Circuit) chips, which are specially designed for mining. A higher frequency means the chip can perform more hash calculations per second, increasing the miner’s chances of finding a valid hash to solve a block. This impacts the overall hash rate of a mining device, which is a critical factor in its efficiency and profitability. Managing frequency is essential to optimize performance, as excessive speed can lead to higher power consumption and greater heat output, requiring advanced cooling solutions.",
    "recloser": "Recloser - A recloser is an automated high-voltage switch that is integral to maintaining reliable power delivery for bitcoin mining operations. It detects and momentarily interrupts power flow when faults occur, such as short circuits or disruptions caused by weather, and automatically restores electricity if the issue is resolved quickly. This feature is vital for bitcoin mining facilities, as it minimizes power outages that could otherwise halt mining activities and impact profitability. When a persistent fault is detected, the recloser locks out after several attempts, requiring manual intervention to ensure continued operation and protect the mining infrastructure.",
    "offtake": "Offtake Pole - An offtake pole is a strategic distribution point in a power line system that extracts electricity from a main transmission line to supply power to specific sites, such as bitcoin mining facilities. It acts as the branch where high-voltage electricity transitions into lower-voltage distribution lines tailored for operational needs. This ensures that the mining facility receives a consistent and adequate power supply essential for maintaining continuous mining activities. The reliability and positioning of the offtake pole are crucial for sustaining the high energy demands of bitcoin mining equipment.",
    "dump valves": "Dump Valves - Dump valves are key components that enable the controlled transfer of collected liquids back to the oil operator. By ensuring liquids like water and NGLs are removed efficiently, these valves help maintain the safe operation of generators used in bitcoin mining. Their functionality prevents potential damage caused by liquid carryover, which could disrupt the combustion process. Overall, dump valves are essential for protecting equipment and sustaining reliable power generation.",
    "gas meter": "gas meter - The ABB flow meter is a precision field instrument that tracks daily gas consumption at bitcoin mining sites. It provides real-time measurements of gas temperature, pressure, flow rate, and cumulative volume, ensuring accurate monitoring of resource usage. This data is critical for optimizing fuel efficiency and maintaining operational oversight. Reliable flow metering supports compliance with safety and regulatory standards in energy-intensive bitcoin mining facilities.",
    "pvs": "Phase Vertical Separator - The 2-phase vertical separator is used to divide well fluids into gas and total liquids, which include water and natural gas liquids (NGLs). Due to their higher density, water and NGLs exit the separator at the bottom, while the lighter methane gas flows out from the top. This process results in a drier residue gas that is ready for use in generators powering bitcoin mining operations. Additionally, the separator can temporarily store gas, acting as a gas battery for periods when well production ceases or fluctuates.",
    "polypipe": "A Poly pipe serves as a vital conduit between oil and gas facilities and bitcoin mining operations, facilitating the secure transfer of gas across a property. This durable pipe structure is designed to manage excess gas volume, ensuring on-site storage when the wells produce intermittently. It acts as a buffer, providing a reserve of gas during periods of low production, ensuring consistent fuel supply for mining operations. Its adaptability and resilience make it a crucial asset in maintaining operational stability.",
    "bpr": "(Back Pressure Regulator) - A back pressure regulator (BPR) like Kimray is essential for managing gas pressure in oil and gas facilities connected to bitcoin mining operations. It ensures that gas is diverted efficiently to the bitcoin mine while maintaining safe operating pressures. When surface pressure exceeds the preset limit, the excess gas is redirected to the flare system, preventing potential operational issues. Multiple manufacturers, including Kimray, Siemens, Emerson, and Watson, offer reliable BPRs tailored for varied industrial needs.",
    "ancillary": "In the context of Bitcoin mining, ancillary services refer to supplementary energy services provided by mining operations to support the stability and efficiency of power grids. These services may include load balancing, demand response, and frequency regulation, where miners adjust power consumption based on grid conditions to maintain reliability. Bitcoin miners, due to their ability to switch on and off rapidly, can offer flexibility in energy usage, which helps grid operators manage fluctuations in supply and demand. By participating in ancillary services, Bitcoin miners can earn additional revenue and contribute to grid stability, making energy consumption more dynamic and responsive to local infrastructure needs.",
    "modbus": "Modbus is a communication protocol developed for industrial #automation systems, allowing devices like sensors, controllers, and actuators to communicate over serial or network connections. It uses a client-server architecture, where a master device (#client) reads from or writes to registers on a slave device (#server), making it ideal for monitoring and control. Modbus is commonly used in systems requiring remote device control and data acquisition due to its simplicity and widespread compatibility. You can manage and control your #PDU sockets remotely with Modbus-TCP. There are specific commands that can help optimize power for connected devices",
    "virtual server": "A virtual server is a software-based server that operates within a physical server, allowing multiple virtual servers to run independently on the same hardware. Each virtual server has its own operating system, resources (CPU, memory, storage), and applications, and it functions like a physical server but with more flexibility and cost-efficiency.",
    "mhz": "In Bitcoin mining, megahertz (MHz) refers to the frequency at which a mining machine's processing chips operate. Specifically, it measures how many millions of cycles per second the hardware's processors execute, which impacts the speed of mining calculations. A higher frequency, measured in MHz, allows the mining machine to perform more calculations in less time, potentially increasing its hash rate. However, higher frequencies also lead to increased power consumption and heat generation, which can affect efficiency and hardware longevity",
    "underclock": "Underclocking is the practice of reducing the clock speed of a hardware component below its default settings. In Bitcoin mining, this is often done to decrease power consumption and heat generation, making the hardware more energy-efficient. While underclocking lowers performance, it can prolong the lifespan of the equipment and reduce operating costs in certain environments.",
    "overclock": "Overclocking refers to the process of increasing the clock speed of a hardware component, such as a CPU or ASIC miner, beyond its factory-set limits. This is done to boost performance and computational power, often resulting in higher hash rates in Bitcoin mining. However, overclocking can increase power consumption, generate more heat, and potentially reduce the lifespan of the hardware if not managed properly.",
    "node": "node - In Bitcoin mining, a node refers to any computer that participates in the Bitcoin network by validating transactions and blocks. Nodes play a crucial role in maintaining the decentralized nature of the blockchain by ensuring the integrity of the ledger. Full nodes download and verify the entire blockchain, while lightweight nodes rely on other full nodes for transaction data. Mining nodes are specialized nodes that perform proof-of-work calculations to solve cryptographic puzzles, enabling them to create new blocks and earn Bitcoin as a reward.",
    "crytography": "Cryptography - The practice of secure communication using mathematical techniques. In Bitcoin, cryptography is used to secure transactions, control the creation of new units, and verify the transfer of assets.",
    "difficulty": "Mining Difficulty - A parameter that adjusts the complexity of the PoW puzzle to maintain a consistent block generation time (approximately every 10 minutes for Bitcoin). It adjusts every 2016 blocks based on total network hash rate",
    "doublespend": "Double-Spending - A potential flaw in digital cash systems where the same digital token can be spent more than once. Bitcoin's blockchain and consensus mechanism prevent double-spending by ensuring that once a transaction is confirmed, it cannot be altered.",
    "fpps": "FPPS (Full Pay Per Share): A mining pool payment method where miners are paid not only for the blocks found by the pool but also receive a share of the transaction fees included in each block, making payments more predictable",
    "crimp": "crimp wire - refers to a method of joining a wire to a connector or terminal by deforming a metal sleeve or terminal around the wire, creating a secure and conductive connection. Crimping is achieved using a crimping tool, which compresses the terminal tightly around the stripped end of the wire. This technique ensures a strong mechanical and electrical bond without the need for soldering. Crimp wires are commonly used in electrical systems, including data centers, automotive wiring, and industrial applications, where secure, reliable connections are required for power and signal transmission",
    "ethernet": "Ethernet - In Bitcoin mining data centers, Ethernet is the backbone for network communication, connecting mining rigs to mining pools and other network infrastructure. It ensures high-speed data transfer of mining job requests and shares (proof-of-work submissions) between the mining devices and the pool servers. Ethernet’s reliability and scalability allow data centers to manage thousands of machines simultaneously, with low latency and high uptime, which is crucial for maximizing mining profitability. By maintaining a stable, high-bandwidth network, mining centers can ensure continuous participation in the blockchain, reducing missed block rewards",
    "usb": "USB (Universal Serial Bus): USB can be found in Bitcoin mining data centers for connecting peripheral devices such as monitoring tools, firmware update devices, or external power supplies to mining rigs. It allows data center technicians to easily plug in monitoring or control equipment to check system performance or update the firmware on ASIC miners. With plug-and-play functionality, USB simplifies maintenance and ensures that devices can be quickly configured without interrupting the mining operations. Though USB is not used for primary mining operations, its role in hardware configuration and peripheral management supports overall data center efficiency",
    "i2c": "I2C (Inter-Integrated Circuit): I2C is used in Bitcoin mining data centers for communication between low-speed peripheral components, such as temperature sensors and power management ICs, and the central controller in mining rigs. The protocol allows the mining controller to monitor and regulate the performance of the hardware by receiving real-time data on temperature, voltage, and power consumption. With a simple two-wire setup (SDA and SCL), I2C is ideal for managing multiple peripheral devices on the same bus, helping optimize the mining hardware’s stability and longevity. This efficient communication ensures that systems remain cool and operational, minimizing downtime due to overheating or other issues.",
    "spi": "SPI (Serial Peripheral Interface): In a Bitcoin mining data center, SPI is commonly used to facilitate high-speed communication between ASIC chips within a mining rig. This protocol ensures that data, such as hash computations and system controls, are efficiently transferred between the master controller and the slave chips in the miner. Since SPI is full-duplex, it allows simultaneous data transmission and reception, making it ideal for the fast-paced processing environment of Bitcoin mining. Its low-latency, high-speed nature ensures that mining equipment can operate at maximum efficiency, which is crucial for achieving higher hash rates",
    "cpulingo": "computer language - a formal system of communication used to instruct computers to perform specific tasks. It consists of syntax (rules) and semantics (meaning) that allow programmers to write commands that a computer can interpret and execute. Computer languages can be classified into several types, including programming languages (like Python, C++, or Java), scripting languages (such as JavaScript or Bash), and markup languages (like HTML or XML). These languages enable humans to write code that computers can process to carry out various functions, from calculations to controlling hardware",
    "init": "init (short for 'initialize') typically refers to a method or function used to set up initial values or configurations for objects, classes, or systems. It prepares variables or objects for use, often by assigning default values or executing setup routines. In object-oriented programming, __init__ is the constructor method in Python, automatically called when an object is instantiated. It ensures that an object begins with the necessary attributes and initial state before being used in operations",
    "java": "Java: Another language used in the development of some Bitcoin libraries and projects, such as the BitcoinJ library, which is often used in Android applications or lightweight wallets",
    "rust": "Rust: Increasingly used for performance-focused Bitcoin development, like in the Rust Bitcoin Library for handling Bitcoin protocols and data structures safely and efficiently",
    "golang": "Go (Golang): Used in some alternative Bitcoin implementations such as btcd, which is a full-node Bitcoin implementation in Go",
    "javascript": "JavaScript: Frequently used in Bitcoin-related web applications and tools, especially with Node.js in projects like bitcore and bcoin",
    "python": "Python - Commonly used for scripting, testing, and developing Bitcoin-related tools, including libraries like bit and bitcoinlib.",
    "c++": "C++ - The main language used for Bitcoin Core, providing high performance and control over system resources. C++ is the primary programming language used to develop Bitcoin Core, the reference implementation of Bitcoin. C++ provides the necessary performance and efficiency to handle Bitcoin's decentralized peer-to-peer network, manage transactions, and maintain the blockchain's distributed ledger. The language’s strong control over memory management and its ability to handle complex, low-level operations are crucial for ensuring the protocol’s security and speed. Additionally, C++ is used to implement key cryptographic functions, such as hashing algorithms (SHA-256), which are central to Bitcoin's proof-of-work mechanism.",
    "dat": "DAT (Delivered at Terminal): The seller delivers the goods, unloaded, at a specified terminal (port, warehouse, etc.) in the buyer’s country. The buyer is responsible for import duties, taxes, and any further transportation.",
    "fas": "FAS (Free Alongside Ship): The seller delivers the goods alongside the buyer's vessel at the port of shipment. The buyer is responsible for loading the goods onto the vessel and for all costs and risks from that point forward",
    "fca": "FCA (Free Carrier): The seller delivers the goods to a carrier or another person nominated by the buyer at the seller’s premises or another agreed-upon location. The risk transfers to the buyer once the goods are handed over to the carrier",
    "cip": "CIP (Carriage and Insurance Paid To): Similar to CPT, but the seller also provides insurance for the goods during transit, covering the buyer's risk until the goods reach the designated destination",
    "cpt": "CPT (Carriage Paid To): The seller pays for transporting the goods to a specified destination but does not bear the risk once the goods are handed over to the carrier. The buyer assumes risk and responsibility after the carrier takes possession of the goods",
    "dap": "DAP (Delivered at Place): The seller is responsible for delivering the goods to a designated place in the buyer’s country, ready for unloading. The buyer is responsible for import duties and unloading the goods",
    "cif": "CIF (Cost, Insurance, and Freight): The seller covers the costs, insurance, and freight to bring the goods to the buyer’s port. However, the buyer assumes the risk once the goods are loaded onto the shipping vesse",
    "fob": "FOB (Free on Board): The seller is responsible for transporting the goods to the port and loading them onto the shipping vessel. The buyer assumes responsibility once the goods are on board",
    "incoterm": "Incoterm stands for International Commercial Terms, a set of rules created by the International Chamber of Commerce (ICC) to standardize the delivery responsibilities between buyers and sellers in international trade. Incoterms define the tasks, costs, and risks involved in the transportation and delivery of goods from the seller to the buyer. They clarify which party is responsible for transportation, insurance, documentation, and customs clearance, as well as when the risk of loss or damage to the goods transfers from the seller to the buyer.",
    "genesis": "Genesis Block is the first block in a blockchain, serving as the foundational block from which all subsequent blocks are linked. In Bitcoin, the Genesis Block was mined by Satoshi Nakamoto on January 3, 2009, and it is unique because it does not reference a previous block, setting the starting point for the entire Bitcoin blockchain. This block contains a special message from Nakamoto referencing a headline from that day’s edition of The Times, emphasizing the motivation for creating Bitcoin. The Genesis Block's significance lies in its immutable role in the history and structure of the blockchain",
    "mw": "Megawatt (MW): A megawatt is equal to 1,000,000 watts or 1,000 kilowatts. It is used to measure large-scale power generation, such as the output of power plants or the energy consumption of entire cities",
    "kilowatt": "Kilowatt (kW): A kilowatt is equal to 1,000 watts. It is commonly used to express the power output of larger machines, electrical systems, or appliances, such as home energy consumption or power plants.",
    "va": "A volt-ampere (VA) is a unit used to measure apparent power in an electrical system. It represents the product of voltage (in volts) and current (in amperes) in an alternating current (AC) circuit. Unlike watts, which measure real power, VA accounts for both real power and reactive power, meaning it reflects the total power supplied, not just what is consumed for useful work. VA is commonly used in rating electrical devices like uninterruptible power supplies (UPS) and transformers",
    "watt": "A watt (W) is the unit of power in the International System of Units (SI), defined as the rate at which energy is transferred or used. One watt is equivalent to one joule of energy per second, and it is used to measure the power of electrical devices, light sources, engines, and other systems that consume or generate energy",
    "joule": "Joule: A joule (J) is a unit of energy in the International System of Units (SI). It is defined as the amount of work done when a force of one newton is applied over a distance of one meter. In simpler terms, one joule is the energy used to move a one-kilogram object by one meter in one second under the force of gravity. Joules are commonly used to measure energy, heat, and work.",
    "exw": "Ex Works (EXW) is an international trade term under Incoterms, which specifies that the seller makes the goods available at their premises (e.g., a factory or warehouse), and the buyer is responsible for all other transportation costs. This includes arranging for pick-up, shipping, customs clearance, insurance, and delivery to the final destination. The risk and responsibility transfer to the buyer as soon as the goods are made available at the seller’s location. In an EXW agreement, the buyer assumes all costs and risks associated with the transportation and importation of the goods",
    "cogs": "Cost of Goods Sold (COGS) represents the direct costs associated with producing goods that a company sells during a given period. These costs include expenses for raw materials, labor, and manufacturing overhead directly tied to production. COGS is subtracted from a company’s revenue to determine its gross profit, reflecting the cost of producing the goods that were sold. It does not include indirect expenses like marketing, distribution, or sales costs.",
    "ddp": "DDP (Delivered Duty Paid) is one of the Incoterms (International Commercial Terms) used in international shipping. Under DDP, the seller is responsible for all costs associated with delivering the goods to the buyer's location, including:Shipping and transportation feesInsurance during transiImport duties and taxesHandling customs clearance at the destination In a DDP agreement, the seller bears the full risk and cost until the goods are delivered to the buyer's premises. The buyer’s responsibility begins only after the goods have been delivered. This term is often used when the seller agrees to handle all logistics and import-related formalities, offering the buyer a seamless, all-inclusive price",
    "j/th": "J/TH stands for Joules per Terahash and is a metric used to measure the energy efficiency of Bitcoin mining hardware, particularly ASIC (Application-Specific Integrated Circuit) miners. It indicates the amount of energy (in joules) that is required to produce one terahash (1 TH/s) of computing power per second.Lower J/TH values signify more energy-efficient machines. For example, an ASIC with a rating of 20 J/TH consumes less power than a machine rated at 30 J/TH to produce the same amount of hashing power, making it more cost-effective in terms of energy consumption. Higher J/TH values mean that more energy is consumed to achieve the same hashrate, leading to higher operational costs",
    "heatmap": "A heatmap in the context of Bitcoin mining, particularly when using a mining management tool like Foreman, is a visual representation that displays the operational status and performance of mining equipment, such as ASIC miners, in a color-coded format. The colors in a heatmap typically reflect various metrics related to the miners' efficiency, temperature, hashrate, and overall health, allowing operators to quickly identify areas of concern or optimal performance within a mining farm.",
    "binary": "Binary language is the fundamental language that computers use to represent and process data. It consists of only two digits, 0 and 1, which are known as binary digits or bits. This system is called binary because it uses a base-2 numeral system, as opposed to the more familiar base-10 (decimal) system that humans typically use",
    "kernel": "The kernel is the core part of an operating system that manages hardware resources and facilitates communication between hardware and software. It acts as a bridge between the applications running on a computer and the underlying physical hardware",
    "i/o": "Input/Output Ports:These include USB, HDMI, audio jacks, and Ethernet ports, allowing the computer to connect with peripherals (e.g., keyboards, mice, monitors, external drives) and network connections",
    "nic": "The NIC (network interface card) allows a computer to connect to a network, either via Ethernet (wired) or Wi-Fi (wireless), enabling internet access and communication with other devices",
    "os": "An operating system is a fundamental layer of software that manages hardware resources and provides services to other software. Examples include MacOS, Windows OS, Linux, Chrome, Android, Ps5, etc.",
    "private": "Private Key: A private key is a secret, randomly generated number that serves as the cornerstone of security in asymmetric encryption systems like Bitcoin's. In the Bitcoin network, the private key has the following roles: Ownership Control: It grants the holder the ability to access and spend the bitcoins associated with its corresponding public key. Digital Signatures: It is used to create digital signatures on transactions, proving that the transaction was initiated by the rightful owner without revealing the private key itself. The security of a private key is paramount; if it is exposed or lost, the associated bitcoins can be stolen or become inaccessible. The private key must be kept confidential and securely stored to protect the user's assets.",
    "public": "Public Key: A public key is a cryptographic code used in asymmetric encryption systems that can be openly shared without compromising security. In the context of Bitcoin and other cryptocurrencies, a public key is derived from a private key through an irreversible mathematical process using elliptic curve cryptography. The public key serves several functions: Address Generation: It is used to create a Bitcoin address, which others use to send bitcoins to the owner. Verification: It allows anyone to verify the authenticity of a digital signature made with the corresponding private key, ensuring that a transaction was authorized by the rightful owner. The public key does not reveal any information about the private key, maintaining the security of the user's funds even when shared openly",
    "utxos": "Unspent Transaction Outputs (UTXOs): Bitcoin's transaction model where transactions consume outputs from previous transactions and produce new outputs for future transactions. UTXOs represent the set of spendable outputs at any given time, forming the basis for tracking ownership and balances without accounts",
    "byzantine": "Byzantine Generals Problem: A classical problem in distributed computing and game theory that describes the difficulty of achieving consensus in a network with potentially malicious participants. Bitcoin addresses this issue by using a proof-of-work system and incentivizing honest behavior, ensuring that consensus can be reached even in the presence of dishonest nodes",
    "sybil": "Sybil Attack Resistance: Bitcoin's proof-of-work mechanism makes it costly for an attacker to create multiple fake identities (Sybil attacks) because each node must contribute significant computational power. This ensures that influence over the network is proportional to computational resources rather than the number of identities",
    "51%": "51% Attack: A scenario where a miner or group of miners controls more than 50 percent of the network's hash rate, potentially allowing them to manipulate the blockchain by reversing transactions or double-spending",
    "cons": "Consensus: The collective agreement among network nodes on the state of the blockchain, ensuring all participants share the same transaction history.",
    "tx": "Transaction A transfer of bitcoins from one address to another, recorded on the blockchain once validated",
    "blockchain": "A blockchain is a distributed ledger with growing lists of records (blocks) that are securely linked together via cryptographic hashes.[1][2][3][4] Each block contains a cryptographic hash of the previous block, a timestamp, and transaction data (generally represented as a Merkle tree, where data nodes are represented by leaves)",
    "/?": "For any command, you can append /? to display detailed help information",
    "pathping": "pathping Description: Combines the functionality of ping and tracert to identify network latency and packet loss.",
    "nbtstat": "nbtstat - Description: Displays protocol statistics and current TCP/IP connections using NetBIOS over TCP/IP (NetBT).",
    "tcpdump": "tcpdump - Captures and analyzes network traffic at a packet level.",
    "host": "Host - A host is any device on a network that can send and receive data, typically having a unique IP address. This term can refer to both clients and servers because any device that participates in a network (and is capable of communication) is considered a host. In other words, host is a broader term that encompasses both the client and server roles, as well as other network device.",
    "server": "Server - A server is a device, software, or system that provides services, data, or resources to clients over a network. Servers listen for client requests and respond accordingly, often serving multiple clients simultaneously. A server can be a dedicated piece of hardware or a software application that performs specific tasks, such as web hosting, file sharing, or database management.",
    "client": "A client is a device, software, or system that initiates communication with a server to request services, data, or resources. Clients rely on servers to fulfill their requests and typically interact with servers over a network. In many cases, clients are end-user devices like computers, smartphones, or applications such as web browsers, email clients, or file-sharing applications",
    "malgo": "Mining Algorithm - A mining algorithm refers to the specific set of rules and procedures that a blockchain network (like Bitcoin) uses to validate and secure transactions. These algorithms typically rely on a form of proof of work, where miners solve complex mathematical problems to add new blocks to the blockchain. Examples of mining algorithms include.",
    "hash": "A hash is the result or output produced by a hash function. It’s a unique string of characters that represents the data. In mining, the goal is to find a specific hash that meets the requirements of the mining algorithm, often referred to as a target. Miners continuously change the data slightly (called nonce) to generate different hashes until they find one that meets the criteria set by the network.",
    "telnet": "telnet- Used to communicate with a remote device or system using the Telnet protocol. Useful for testing open ports.",
    "getmac": "getmac - Retrieves the media access control (MAC) address and list of network protocols associated with each address for all network adapters.",
    "arp": "arp - Displays and modifies entries in the Address Resolution Protocol (ARP) cache, which contains IP addresses and their resolved Ethernet or physical addresses.",
    "netstat": "netstat - Shows active network connections, listening ports, and network protocol statistics.",
    "nslookup": "nslookup - Queries DNS servers to obtain domain name or IP address information.",
    "tracert": "tracert - Determines the route taken to a destination by sending ICMP echo requests to each hop along the way.",
    "ping": "ping - Sends ICMP echo requests to a host to check network connectivity and measure response time.",
    "ipconfig": "ipconfig - Displays all current TCP/IP network configuration values and refreshes DHCP and DNS settings.",
    "ecdsa": "Elliptic Curve Digital Signature Algorithm (ECDSA): A cryptographic algorithm used in Bitcoin for creating digital signatures. It ensures authenticity and non-repudiation of transactions",
    "cryptographic hash functions": "Cryptographic Hash Function: A mathematical algorithm that transforms input data into a fixed-size string of bytes. It is deterministic, one-way, and collision-resistant, properties essential for blockchain security",
    "halving": "Block Reward Halving: The periodic reduction of the block reward by 50%, which occurs approximately every 210,000 blocks (about every 4 years). This mechanism controls the issuance rate of new bitcoins",
    "p2p": "Peer-to-Peer (P2P) Network - A decentralized communications model where each node has equivalent capabilities and responsibilities. Bitcoin operates on a P2P network for transaction and block propagation",
    "dlt": "Distributed Ledger Technology (DLT) - A decentralized database managed by multiple participants across multiple nodes. Bitcoin's blockchain is a type of DLT",
    "bft": "Byzantine Fault Tolerance (BFT) - The ability of a distributed network to reach consensus despite the presence of malicious actors or faulty nodes. Bitcoin's PoW consensus mechanism provides probabilistic BFT",
    "merkle": "Merkle Tree - A data structure used to efficiently summarize and verify the integrity of large sets of data. In Bitcoin, Merkle trees are used to summarize all transactions in a block",
    "stratum": "Stratum Protocol - A client-server protocol used in mining pools that enables efficient transmission of mining jobs and submission of results, reducing network overhead and latency.",
    "bpd": "Block Propagation Delay - The time it takes for a newly mined block to be transmitted and validated across the network. Minimizing propagation delay is crucial for reducing orphaned blocks and maintaining network efficiency",
    "fpga": "Field-Programmable Gate Array (FPGA): Integrated circuits that can be reprogrammed after manufacturing to perform specific tasks. FPGAs were used in early Bitcoin mining but have been largely supplanted by ASICs due to efficiency constraints",
    "nonce": "Nonce: An arbitrary number used only once in cryptographic communication. In Bitcoin mining, miners increment the nonce value to find a hash output below the target difficulty threshold",
    "pow": "Proof of Work (PoW): A consensus mechanism that requires miners to perform computational work to propose new blocks. It secures the network by making it computationally expensive to manipulate the blockchain",
    "sha-256": "SHA-256 Hashing Algorithm - A cryptographic hash function used in Bitcoin's Proof-of-Work (PoW) algorithm. Miners repeatedly compute SHA-256 hashes to solve computational puzzles and validate new blocks.",
    "gpu": "GPU (Graphics Processing Unit) is a specialized processor designed to accelerate the rendering of images, videos, and animations by performing parallel processing tasks, commonly used in both graphical applications and general-purpose computing tasks such as AI and data processing.",
    "cooling": "Cooling (e.g., Fans or Heatsinks) - Devices that prevent overheating by dissipating heat generated by the CPU and other components",
    "uefi": "Unified Extensible Firmware Interface - also known as BIOS(Basic Input/Output System), Firmware that initializes hardware during POST and loads the operating system.",
    "ram": "RAM (Random Access Memory) - Volatile memory that stores data and instructions for the CPU to access while the server is running.",
    "motherboard": "Motherboard (control board) - The main circuit board of the server that connects and allows communication between all components",
    "cpu": "CPU (Central Processing Unit) - The server's processor that executes instructions and performs computations.",
    "route": "route - Displays or modifies the routing table, showing the paths network traffic takes to reach other networks.",
    "nmap": "nmap - Scans networks to discover hosts, services, and security vulnerabilities.",
    "dig": "dig - Performs DNS lookups to retrieve detailed information about domain names and DNS records",
    "arp!": "arp - Displays and modifies the Address Resolution Protocol (ARP) table, which maps IP addresses to MAC addresses",
    "xconfig": "ipconfig (Windows) / ifconfig (Linux/Unix) - Displays the current network configuration of a device, including IP addresses and network interfaces",
    "tracex": "traceroute (Linux) / tracert (Windows) - Displays the path packets take to reach a network host, identifying each hop along the route",
    "nm": "Nanometers (nm): Used to measure the wavelength of light in optical fibers, with common transmission windows around 850 nm, 1310 nm, and 1550 nm for multi-mode and single-mode fibers",
    "ber": "Bit Error Rate (BER): A unitless measurement that describes the number of errors in the transmitted data, providing insight into the link's overall quality.",
    "latency": "Latency (ms): Measured in milliseconds, latency refers to the delay in transmitting data across a network link, important for detecting performance issues",
    "linkspeed": "Link Speed (Mbps, Gbps): The rate at which data is transmitted across the link, typically measured in megabits per second (Mbps) or gigabits per second (Gbps)",
    "attenuator": "Attenuators: Devices used to reduce the power of an optical signal to prevent overloading sensitive equipment at the receiving end",
    "dbm": "dBm refers to decibels relative to 1 milliwatt of optical power, commonly used to measure the absolute power in a fiber optic linkSo, while light energy itself isn’t directly measured in decibels, decibels are used to describe signal strength or loss in fiber optic communications based on the power levels of the light signal.",
    "splice": "Fiber Splices - The process of joining two fiber optic cables end-to-end, either through mechanical means or fusion, to ensure a continuous data path.",
    "patch panels": "Hardware components used to organize and connect multiple fiber optic or copper cables within a network, providing easy access and management of connections",
    "transceivers": "Transceivers (SFP/SFP+/QSFP): Small, pluggable modules that convert electrical signals to optical signals (and vice versa) for data transmission over fiber optic or copper networks.",
    "fiber": "A fiber optic cable is a high-speed data transmission medium that uses strands of glass or plastic fibers to transmit information as light pulses over long distances with minimal signal loss",
    "packet": "Packets are transmitted across networks through a process called packet switching, where data is broken into small chunks (packets) and sent individually across the network. Each packet includes the destination address and follows the most efficient path, potentially through multiple routers and switches, before being reassembled into the original data at the destination. The transmission process includes error-checking and acknowledgment to ensure all packets arrive correctly",
    "vlan": "VLAN (Virtual Local Area Network) is used to logically segment a physical network into separate, isolated sub-networks to improve security and manageability within the same infrastructure",
    "vpn": "VPN (Virtual Private Network) is used to securely connect remote devices to a private network over the internet, ensuring encrypted data transmission.",
    "mesh": "Mesh Network - A mesh network is a type of network topology where each node (device) connects directly to multiple other nodes, allowing for data to be transmitted along the most efficient path. If one node fails, the network can automatically reroute data using the remaining nodes, making mesh networks highly reliable and resilient, especially for large areas or where wired infrastructure is difficult",
    "man": "MAN (Metropolitan Area Network) - A MAN is a network that covers a larger geographic area than a LAN but smaller than a WAN, typically used to connect multiple networks across a city or metropolitan region.",
    "lan": "LAN (Local Area Network) - A LAN is a network that connects computers and devices within a small, localized area such as a home, office, or building, allowing for data sharing and communication",
    "wan": "WAN (Wide Area Network) - A WAN is a network that spans a large geographic area, such as a city, country, or even globally, connecting multiple smaller networks like LANs for long-distance communication.",
    "lilo": "LILO (Linux Loader) is a simpler bootloader that requires manual updates after configuration changes and lacks the flexibility and troubleshooting features of GRUB",
    "grub": "GRUB (GRand Unified Bootloader) is a powerful bootloader that supports multiple operating systems, offers dynamic configuration, and includes an interactive command-line interface for troubleshooting",
    "pxe": "Preboot Execution Environment Server - is a network service that enables computers to boot and load an operating system remotely over a network, without requiring a local hard drive or operating system, typically used for network-based OS installations and system imaging",
    "static": "Static IP - is a manually assigned, fixed IP address given to a device, ensuring its consistent identification on a network.",
    "dhcp": "Dynamic Host Configuration Protocol - automatically assigns IP addresses to devices on a network, ensuring efficient and temporary use of available IPs",
    "otdr": "Optical Time Domain Reflectometers - OTDRs are advanced tools that use a pulse of light to measure the distance and characteristics of the fiber optic cable. They provide a graphical representation of the fiber’s behavior, helping to identify faults, breaks, or other issues",
    "vfl": "visual fault locator - VFL will detect optical signals and locate faults in the fiber optic cable. This handheld device emits a low-level laser beam that illuminates the fiber, making it visible to the naked eye",
    "ack": "ACK (Acknowledge) - Finally, the initiating device (client) responds with a TCP segment with the ACK flag set, acknowledging the server’s SYN segment by incrementing the server’s sequence number by 1. At this point, both devices have agreed on the sequence numbers, and the connection is fully established, allowing data transmission to begin",
    "synack": "SYN-ACK (Synchronize-Acknowledge) - The receiving device (server) responds with a TCP segment that has both the SYN and ACK (acknowledge) flags set. The SYN flag signals the server's sequence number, while the ACK flag acknowledges the client’s SYN by incrementing the client’s sequence number by 1. This step confirms that the server has received the client’s request to establish a connection",
    "syn": "SYN (Synchronize) - The initiating device (client) sends a TCP segment with the SYN (synchronize) flag set to the receiving device (server). This message contains the client’s initial sequence number, used to synchronize the sequence numbers for data transmission",
    "tcp3": "TCP 3-way handshake is a process used to establish a reliable connection between two devices (client and server) in a Transmission Control Protocol (TCP) network",
    "ssd": "Solid State Drive - (SSD) is a storage device that uses flash memory to store data electronically, offering faster performance and no moving parts",
    "hdd": "Hard Disk Drive - A Hard Disk Drive (HDD) is a traditional storage device that uses spinning magnetic disks to read and write data mechanically",
    "e2e": "End-to-End Testing -  This involves using a light source and a power meter at both ends of the cable to verify the integrity of the fiber and ensure minimal loss",
    "mmfiber": "Multi-Mode Fiber uses a larger core (about 50-62.5 microns) to transmit multiple light paths, which is more suitable for shorter distances with lower bandwidth",
    "smfiber": "Single Mode Fiber uses a small core (about 9 microns) to transmit light in a single path, ideal for long-distance, high-bandwidth data transmission.",
    "mbr": "Master Boot Record (MBR) is located in the first sector of a storage device, such as a hard drive or SSD, specifically at sector 0. It contains the bootloader and partition table, which are essential for starting the boot process and managing partitions on the drive.",
    "boot": "Boot refers to the sequence in which the system loads the operating system after the POST is successfully completed, starting the computer for use.",
    "post": "POST (Power-On Self-Test) is a diagnostic process performed by the BIOS when a computer is powered on to check the hardware components and ensure they are functioning properly before booting",
    "south": "Southbridge - The Southbridge is responsible for managing lower-speed peripheral interfaces such as USB, SATA, and audio, serving as a bridge between the CPU and these slower devices.",
    "north": "Northbirdge - The Northbridge is a chipset in a computer's motherboard that connects the CPU to high-speed components like the RAM, graphics card (via PCIe), and often manages communication with the Southbridge.",
    "bios": "BIOS (Basic Input/Output System) - also known as Unified Extensible Firmware Interface, is a program that initializes and tests hardware components during the startup process of a computer and loads the operating system. The BIOS is a type of firmware, as it is permanently programmed into the computer's motherboard to control essential hardware functions",
    "dns": "Domain Name Service - is a system that translates human-readable domain names (like bitcoinversus.tech) into machine-readable IP addresses, enabling web browsers to locate and access websites",
    "hub": "Hub - a basic network device that connects multiple devices to a single network, primarily forwarding data to a central server without managing communication between devices on the same network.",
    "switch": "Switch- a device that enables communication between multiple devices within a Local Area Network (LAN), efficiently managing data traffic between them",
    "router": "Router - A device that serves as the central hub for managing connections between devices on a LAN and external networks, such as the internet, directing data traffic between them.",
    "url": "URL - The mining pool URL is the address that directs your Bitcoin miner to connect and contribute its hashing power to the pool. The mining pool URL typically follows the format stratum+tcp://<pool_address>:<port_number>.",
    "port": "Port Number - The port number specifies the entry point for communication between your Bitcoin miner and the mining pool server, commonly used to select the difficulty level or encryption method.",
    "rsi": "Relative Strength Index - The Relative Strength Index (RSI) is a momentum oscillator used in technical analysis to measure the speed and change of Bitcoin's price movements, indicating overbought or oversold conditions based on its recent trading performance",
    "hydrocool": "hydrocooling - a form of cooling for bitcoin mining machines that involves circulating water or a water-based coolant through a closed system to absorb and remove heat from the hardware, enabling efficient temperature regulation and enhanced performance",
    "immersion": "immersion coooling - involves submerging mining hardware in a thermally conductive but electrically insulating liquid to efficiently dissipate heat, enabling higher performance and energy efficiency compared to traditional air cooling methods. Man use dielectric fluids such as mineral oil or biodegradable oil",
    "motor": "An electromagnetic induction motor for exhaust fans in air-cooled Bitcoin mining operations is a device that converts electrical energy into mechanical energy to drive the fan, using the principle of electromagnetic induction to create rotational motion that efficiently expels heat from the mining environment",
    "hfuel": "Hydrogen fuel cells generate electricity by combining hydrogen and oxygen in an electrochemical process, producing water as the only byproduct",
    "wave": "Wave energy - converts the up-and-down motion of ocean waves into electricity through specialized devices that capture and transfer the energy",
    "tidal": "Tidal energy - generates electricity by capturing the kinetic energy of moving water caused by tides and ocean currents to turn turbines",
    "biomass": "Biomass energy is produced by burning organic materials, such as wood, crop waste, or animal waste, to generate heat and electricity",
    "multi": "multimeter - a versatile tool for measuring voltage, current, and resistance. Bitcoin mining engineers use this tool to trouble shoot different electrical problems",
    "wind": "Wind energy - produced by using wind turbines to convert the kinetic energy of wind into electrical power",
    "sol": "Solar energy - harnesses sunlight through photovoltaic cells or solar thermal systems to generate electricity directly from the sun's rays.",
    "hydropower": "Hydropower - generates electricity by using the flow of water, typically from dams, to turn turbines that produce electrical power",
    "nuke": "Nuclear Energy - Nuclear energy is produced by splitting atoms of uranium or other heavy elements in a controlled reaction, releasing heat to generate electricity.",
    "fossil": "Fossil Fuels (Coal, Oil, Natural Gas): Fossil fuels are energy sources formed from the remains of ancient organisms that are burned to generate electricity, releasing carbon dioxide as a byproduct",
    "peakoff": "Peak off times are periods of lower electricity demand and cheaper energy, usually during late evenings and early mornings",
    "peakon": "Peak on - Peak on times are periods of high electricity demand and costs, typically during business hours.",
    "lfl": "Large flexible loads - the ability of mining operations to adjust their energy consumption in response to grid demands, often by ramping down during peak times or increasing usage when there is excess power available. This flexibility allows miners to participate in demand response programs, stabilizing the grid while optimizing their energy costs",
    "psu": "Power Supply Unit - a critical hardware component that converts electrical power into a form usable by the computer's internal components.",
    "hb": "Hashboard - are specialized circuit boards used in Bitcoin mining machines, particularly in ASIC miners.",
    "cb": "Control Board - The control board acts as the communication bridge between the miner's hashboards and the external network (e.g., mining pool, internet).",
    "th/s": "Terrahash per second - a unit of measurement used to describe the computational power or hash rate of a Bitcoin mining machine or network.",
    "$/kwh": "Cost per Kilowatt-Hour - the amount of money charged for consuming one kilowatt-hour of electrical energy, (ex. $0.10/kWh). Used to calculate the cost of electricity usage over time.",
    "ip": "IP Address - a unique numerical identifier assigned to each device connected to a computer network that uses the Internet Protocol for communication.",
    "sn": "Serial Number - a unique identifier assigned to a specific item, device, or product by the manufacturer.",
    "mac": "Media Access Control Address - a unique identifier assigned to network interfaces for communication on the physical network segment.",
    "it": "Information Technology - a set of related fields that encompass computer systems, software, programming languages, and data and information processing, and storage.",
    "api": "Application Programming Interface - a set of rules, protocols, and tools that enables software applications to communicate with each other, exchange data, and share functionality.",
    "firm": "Firmware - is a specialized software program embedded in hardware devices that provides low-level control and operates the device's functions.",
    "asic": "Application-Specific Integrated Circuit - A custom-designed microchip optimized for a specific task. Performs specialized computations(i.e. a hash).",
    "hash$": "Hashprice - The hashprice metric is a financial measure used in the cryptocurrency mining industry to evaluate the daily revenue a miner can generate per unit of hash rate, typically expressed in dollars per terahash per day ($TH/day) A high hashprice signals increased earnings per TH/s, often due to higher Bitcoin prices or lower network difficulty, benefiting miners. Conversely, a low hashprice reflects reduced revenue per TH/s, typically due to lower Bitcoin prices or higher difficulty, challenging less efficient miners.",
    "pool": "Mining pool - a collective group of miners who combine their computational resources over a network to increase their chances of successfully mining a block and earning Bitcoin rewards.",
    "form": "Transformer - An electrical device that transfers energy between two or more circuits through electromagnetic induction, used in Bitcoin mining to step up or step down voltage levels according to the power requirements of the mining hardware.",
    "gear": "Switchgear - An assembly of electrical disconnect switches, fuses, or circuit breakers used to control, protect, and isolate electrical equipment in a Bitcoin mining operation to enhance safety and manage load distribution",
    "pdu": "Power Distrubution Unit - A device that distributes electrical power to various components or systems within a Bitcoin mining setup, typically from a single source to multiple mining rigs",
    "disk": "Disk Management (in the context of downloading and putting firmware to a new Bitcoin machine) – The process of preparing, configuring, and maintaining the storage system on a Bitcoin mining device, which includes downloading the appropriate firmware and installing it to ensure the machine operates with the latest updates and optimal settings",
    "ui": "User Interface - also known as Graphical User Interface (GUI) A visual part of a computer application or operating system through which a user interacts with a computer or software using graphical icons, visual indicators, and text.",
    "gen": "Genesis Block - The first block of the Bitcoin blockchain, created by Bitcoin's pseudonymous founder, Satoshi Nakamoto, on January 3, 2009. This foundational block, also known as Block 0, contains a special embedded message and serves as the starting point of the Bitcoin network. The 50 BTC reward from the Genesis Block is unspendable due to its unique construction",
    "air": "Air Cooling - A method of cooling Bitcoin mining equipment by using fans or blowers to circulate air across the hardware, dissipating heat generated by the mining process. This is the most common and traditional cooling method, relying on airflow to maintain optimal operating temperatures for mining rigs",
    "3p": "3 Phase Electricity - Three-phase electricity is a type of electrical power distribution that uses three alternating currents, each phase offset by one-third of the cycle to provide a continuous flow of energy",
    "1p": "Single Phase Electricity - One-phase electricity, or single-phase power, involves a single alternating current that delivers electric power in a unidirectional flow, typically used in residential properties.",
    "satoshi": "Satoshi Nakamoto - the pseudonymous person or group who developed Bitcoin, authored its original white paper, and designed and launched the first version of the Bitcoin software",
    "sat": "Sat - A satoshi, often abbreviated as sat, is the smallest unit of the Bitcoin cryptocurrency, named after its creator, Satoshi Nakamoto. One satoshi is equal to one hundred millionth of a single Bitcoin, or 0.00000001 BTC",
    "acdc": "Alternating Current to Direct Current - In a Bitcoin mining PSU, alternating current (AC) from the power grid is converted to direct current (DC) to supply the stable and continuous power required by the mining hardware. This conversion is essential because the mining machines' components, like ASIC chips, operate on DC power for efficient and consistent performance",
    "heatdiss": "Heat Dissipation - Heat dissipation from the exhaust at air-cooled Bitcoin mining facilities involves releasing the excess heat generated by mining hardware into the environment. Various methods to utilize this heat include redirecting it for residential or industrial heating, greenhouse farming, or even in sustainable energy projects to improve overall energy efficiency",
    "ppa": "Power Purchase Agreement - an arrangement in which a third-party developer installs, owns, and operates an energy system on a customer’s property. The customer then purchases the system's electric output for a predetermined period. A PPA allows the customer to receive stable and often low-cost electricity with no upfront cost, while also enabling the owner of the system to take advantage of tax credits and receive income from the sale of electricity. Though most commonly used for renewable energy systems, PPAs can also be applied to other energy technologies such as combined heat and power (CHP).",
}

def lexicon_search(query: str, limit: int = 8) -> list[tuple[str, str, str]]:
    """Case-insensitive prefix-first search of local PEI and mining definitions."""
    q = query.casefold().strip()
    entries = [(k, v, "PEI") for k, v in PEI_DEFINITIONS.items()]
    entries += [(k, v, "Bitcoin Mining Lexicon") for k, v in MINING_LEXICON.items()]
    if not q:
        return []
    entries = [e for e in entries if q in e[0].casefold() or q in e[1].casefold()]
    entries.sort(key=lambda e: (0 if e[0].casefold() == q else 1 if e[0].casefold().startswith(q) else 2 if q in e[0].casefold() else 3, e[0].casefold()))
    return entries[:max(0, limit)]


@dataclass
class SimulationInputs:
    start_value: float = 75000.0
    power_growth: float = 0.15
    efficiency_improvement: float = 0.07
    lag_start: float = 0.50
    lag_decay: float = 0.10
    start_year: int = 2025
    end_year: int = 2040
    projection_start_year: int = date.today().year + 1
    contraction_interval: int = 7
    contraction_severity: float = 0.0
    contraction_decay: float = 0.15


@dataclass
class ScenarioDefinition:
    name: str
    power_growth: float
    efficiency_improvement: float
    lag_start: float
    lag_decay: float


@dataclass
class NetworkInputs:
    start_value: float = 75000.0
    power_growth_mean: float = 0.15
    power_growth_std: float = 0.04
    efficiency_improvement_mean: float = 0.07
    efficiency_improvement_std: float = 0.02
    difficulty_growth_mean: float = 0.11
    difficulty_growth_std: float = 0.03
    fee_pressure_mean: float = 0.03
    fee_pressure_std: float = 0.02
    energy_price_mean: float = 0.05
    energy_price_std: float = 0.015
    lag_start: float = 0.50
    lag_decay: float = 0.10
    years: int = 15
    iterations: int = 1500
    random_seed: int = 34
    start_year: int = 2025
    projection_start_year: int = date.today().year + 1
    contraction_interval: int = 7
    contraction_severity: float = 0.0
    contraction_decay: float = 0.15


def _percentile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        raise ValueError("No values available for percentile calculation.")
    if not 0.0 <= q <= 1.0:
        raise ValueError("Percentile must be between 0 and 1.")
    if len(sorted_values) == 1:
        return float(sorted_values[0])

    position = (len(sorted_values) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = position - lower
    return float(sorted_values[lower] * (1.0 - weight) + sorted_values[upper] * weight)


def projection_adjustment(year: int, projection_start_year: int, lag_start: float,
                          lag_decay: float, contraction_interval: int = 7,
                          contraction_severity: float = 0.0,
                          contraction_decay: float = 0.15) -> tuple[float, float]:
    """Return convergence and optional one-year contraction multipliers.
    
    The first forecast year uses the initial lag; contraction shocks begin
    after a full interval and weaken geometrically per event. No historical
    observation or unlagged PEI is changed.
    """
    if contraction_interval < 1:
        raise ValueError("Contraction interval must be at least one year.")
    for name, value in (("initial lag", lag_start), ("lag decay", lag_decay),
                        ("contraction severity", contraction_severity),
                        ("contraction decay", contraction_decay)):
        if not 0.0 <= value < 1.0:
            raise ValueError(f"{name} must be in [0, 1).")
    age = year - projection_start_year
    if age < 0:
        return 1.0, 1.0
    lag = 1.0 - lag_start * (1.0 - lag_decay) ** age
    contraction = 1.0
    if age > 0 and age % contraction_interval == 0:
        event_index = age // contraction_interval - 1
        contraction = 1.0 - contraction_severity * (1.0 - contraction_decay) ** event_index
    return lag, contraction


def validate_simulation_inputs(inputs: SimulationInputs) -> None:
    if not all(math.isfinite(value) for value in asdict(inputs).values()):
        raise ValueError("All model inputs must be finite.")
    if inputs.end_year - inputs.start_year > 100:
        raise ValueError("Model horizon must not exceed 100 years.")
    if inputs.power_growth > 0.80 or inputs.efficiency_improvement > 0.75:
        raise ValueError("Growth and efficiency must remain within the stochastic model bounds (80% and 75%).")
    if inputs.start_value <= 0:
        raise ValueError("Start value must be greater than zero.")
    if inputs.end_year <= inputs.start_year:
        raise ValueError("End year must be greater than start year.")
    if inputs.power_growth <= -1.0:
        raise ValueError("Power growth must stay above -100%.")
    if not 0.0 <= inputs.efficiency_improvement < 0.95:
        raise ValueError("Efficiency improvement must be between 0% and 95%.")
    if not 0.0 <= inputs.lag_start < 1.0:
        raise ValueError("Initial lag must be between 0% and 100%.")
    if not 0.0 <= inputs.lag_decay < 1.0:
        raise ValueError("Lag decay must be between 0% and 100%.")
    projection_adjustment(inputs.projection_start_year, inputs.projection_start_year,
                          inputs.lag_start, inputs.lag_decay, inputs.contraction_interval,
                          inputs.contraction_severity, inputs.contraction_decay)


def valuation_divergence(actual_price: float, relative_price: float) -> float:
    """Percent divergence from unadjusted theoretical relative price."""
    if not math.isfinite(actual_price) or not math.isfinite(relative_price) or actual_price < 0 or relative_price <= 0:
        raise ValueError("Actual price must be nonnegative; relative price must be positive; both finite.")
    return 100.0 * (actual_price - relative_price) / relative_price


def build_price_series(inputs: SimulationInputs) -> dict:
    """Build deterministic PEI value and its component multipliers."""
    validate_simulation_inputs(inputs)

    years = list(range(inputs.start_year, inputs.end_year + 1))
    power_multiplier: list[float] = []
    efficiency_multiplier: list[float] = []
    pei_multiplier: list[float] = []
    lag_factor: list[float] = []
    contraction_factor: list[float] = []
    unlagged_values: list[float] = []
    values: list[float] = []

    for year in years:
        x = year - inputs.start_year
        power = (1.0 + inputs.power_growth) ** x
        efficiency = (1.0 / (1.0 - inputs.efficiency_improvement)) ** x
        combined = power * efficiency
        lag, contraction = projection_adjustment(year, inputs.projection_start_year,
            inputs.lag_start, inputs.lag_decay, inputs.contraction_interval,
            inputs.contraction_severity, inputs.contraction_decay)
        unlagged = inputs.start_value * combined
        value = unlagged * lag * contraction

        power_multiplier.append(power)
        efficiency_multiplier.append(efficiency)
        pei_multiplier.append(combined)
        lag_factor.append(lag)
        contraction_factor.append(contraction)
        unlagged_values.append(unlagged)
        values.append(value)

    return {
        "years": years,
        "raw_values": values,
        "values_m": [value / 1e6 for value in values],
        "unlagged_values": unlagged_values,
        "unlagged_values_m": [value / 1e6 for value in unlagged_values],
        "power_multiplier": power_multiplier,
        "efficiency_multiplier": efficiency_multiplier,
        "pei_multiplier": pei_multiplier,
        "lag_factor": lag_factor,
        "contraction_factor": contraction_factor,
        "growth_ratio": (1.0 + inputs.power_growth) / (1.0 - inputs.efficiency_improvement),
    }


def build_monte_carlo_overlay(
    inputs: SimulationInputs,
    iterations: int = 1000,
    seed: int = 42,
) -> dict:
    """Simulate pathwise PEI uncertainty so dispersion compounds through time."""
    validate_simulation_inputs(inputs)
    if not 25 <= iterations <= 50000:
        raise ValueError("Monte Carlo iterations must be between 25 and 50,000.")

    rng = random.Random(seed)
    years = list(range(inputs.start_year, inputs.end_year + 1))
    p_std = max(0.01, abs(inputs.power_growth) * 0.20)
    e_std = max(0.008, abs(inputs.efficiency_improvement) * 0.20)
    lag_decay_std = max(0.01, inputs.lag_decay * 0.15)

    samples: list[list[float]] = []
    for _ in range(iterations):
        power = 1.0
        efficiency = 1.0
        path: list[float] = []
        path_lag_decay = max(0.0, min(0.95, rng.gauss(inputs.lag_decay, lag_decay_std)))

        for year in years:
            x = year - inputs.start_year
            if x > 0:
                p_draw = max(-0.95, min(0.80, rng.gauss(inputs.power_growth, p_std)))
                e_draw = max(0.0, min(0.75, rng.gauss(inputs.efficiency_improvement, e_std)))
                power *= 1.0 + p_draw
                efficiency *= 1.0 / (1.0 - e_draw)

            lag, contraction = projection_adjustment(year, inputs.projection_start_year,
                inputs.lag_start, path_lag_decay, inputs.contraction_interval,
                inputs.contraction_severity, inputs.contraction_decay)
            path.append(inputs.start_value * power * efficiency * lag * contraction)

        samples.append(path)

    p10: list[float] = []
    p50: list[float] = []
    p90: list[float] = []
    for index in range(len(years)):
        column = sorted(path[index] for path in samples)
        p10.append(_percentile(column, 0.10))
        p50.append(_percentile(column, 0.50))
        p90.append(_percentile(column, 0.90))

    return {
        "years": years,
        "iterations": iterations,
        "method": "pathwise_compounded_parameter_uncertainty",
        "p10": p10,
        "p50": p50,
        "p90": p90,
    }


def build_quick_noise_overlay(series: dict, iterations: int = 250, seed: int = 42) -> dict:
    if not 25 <= iterations <= 50000:
        raise ValueError("Monte Carlo iterations must be between 25 and 50,000.")

    rng = random.Random(seed)
    base_values = series["raw_values"]
    samples: list[list[float]] = []
    for _ in range(iterations):
        curve = []
        for value in base_values:
            noise = max(0.55, min(1.45, rng.gauss(1.0, 0.08)))
            curve.append(value * noise)
        samples.append(curve)

    p10, p50, p90 = [], [], []
    for col in range(len(base_values)):
        column = sorted(sample[col] for sample in samples)
        p10.append(_percentile(column, 0.10))
        p50.append(_percentile(column, 0.50))
        p90.append(_percentile(column, 0.90))

    return {
        "years": series["years"],
        "method": "v7_independent_noise_sensitivity",
        "iterations": iterations,
        "p10": p10,
        "p50": p50,
        "p90": p90,
    }


def build_default_scenarios(inputs: SimulationInputs) -> list[ScenarioDefinition]:
    validate_simulation_inputs(inputs)
    return [
        ScenarioDefinition(
            name="base_case",
            power_growth=inputs.power_growth,
            efficiency_improvement=inputs.efficiency_improvement,
            lag_start=inputs.lag_start,
            lag_decay=inputs.lag_decay,
        ),
        ScenarioDefinition(
            name="conservative",
            power_growth=max(inputs.power_growth - 0.04, -0.95),
            efficiency_improvement=max(inputs.efficiency_improvement - 0.02, 0.0),
            lag_start=min(inputs.lag_start + 0.08, 0.95),
            lag_decay=max(inputs.lag_decay - 0.03, 0.01),
        ),
        ScenarioDefinition(
            name="accelerated",
            power_growth=min(inputs.power_growth + 0.05, 0.80),
            efficiency_improvement=min(inputs.efficiency_improvement + 0.02, 0.75),
            lag_start=max(inputs.lag_start - 0.08, 0.0),
            lag_decay=min(inputs.lag_decay + 0.03, 0.95),
        ),
    ]


class NetworkRegimeSimulator:
    """Directional network/mining-economics overlay, not a full miner P&L model."""

    def __init__(self, inputs: NetworkInputs | None = None) -> None:
        self.inputs = inputs or NetworkInputs()
        if self.inputs.iterations < 25:
            raise ValueError("Network-regime iterations must be at least 25.")
        if self.inputs.years < 1:
            raise ValueError("Network-regime years must be positive.")
        self.rng = random.Random(self.inputs.random_seed)

    @staticmethod
    def _clamp(value: float, low: float, high: float) -> float:
        return max(low, min(high, value))

    def _draw(self, mean: float, std: float, low: float, high: float) -> float:
        return self._clamp(self.rng.gauss(mean, std), low, high)

    def _run_path(self) -> list[dict]:
        power_multiplier = 1.0
        efficiency_multiplier = 1.0
        difficulty_multiplier = 1.0
        fee_multiplier = 1.0
        energy_multiplier = 1.0
        points: list[dict] = []

        for year in range(self.inputs.years + 1):
            if year == 0:
                power_growth = self.inputs.power_growth_mean
                efficiency_improvement = self.inputs.efficiency_improvement_mean
                difficulty_growth = self.inputs.difficulty_growth_mean
                fee_pressure = self.inputs.fee_pressure_mean
                energy_price = self.inputs.energy_price_mean
            else:
                power_growth = self._draw(self.inputs.power_growth_mean, self.inputs.power_growth_std, -0.20, 0.60)
                efficiency_improvement = self._draw(
                    self.inputs.efficiency_improvement_mean,
                    self.inputs.efficiency_improvement_std,
                    0.0,
                    0.40,
                )
                difficulty_growth = self._draw(
                    self.inputs.difficulty_growth_mean,
                    self.inputs.difficulty_growth_std,
                    -0.05,
                    0.40,
                )
                fee_pressure = self._draw(self.inputs.fee_pressure_mean, self.inputs.fee_pressure_std, -0.05, 0.20)
                energy_price = self._draw(self.inputs.energy_price_mean, self.inputs.energy_price_std, 0.01, 0.25)

                power_multiplier *= 1.0 + power_growth
                efficiency_multiplier *= 1.0 / (1.0 - efficiency_improvement)
                difficulty_multiplier *= 1.0 / (1.0 + difficulty_growth)
                fee_multiplier *= 1.0 + fee_pressure
                # Directional pressure proxy: higher $/kWh suppresses the modeled value path.
                energy_multiplier *= 1.0 / (1.0 + energy_price * 4.0)

            lag, contraction = projection_adjustment(self.inputs.start_year + year,
                self.inputs.projection_start_year, self.inputs.lag_start, self.inputs.lag_decay,
                self.inputs.contraction_interval, self.inputs.contraction_severity,
                self.inputs.contraction_decay)
            current_value = (
                self.inputs.start_value
                * power_multiplier
                * efficiency_multiplier
                * difficulty_multiplier
                * fee_multiplier
                * energy_multiplier
                * lag
                * contraction
            )
            resilience_score = (
                (1.0 + power_growth)
                * (1.0 / max(1e-9, 1.0 - efficiency_improvement))
                * (1.0 + fee_pressure)
                / max(1e-9, (1.0 + difficulty_growth) * (1.0 + energy_price))
            )

            points.append(
                {
                    "year_index": year,
                    "value": current_value,
                    "power_growth": power_growth,
                    "efficiency_improvement": efficiency_improvement,
                    "difficulty_growth": difficulty_growth,
                    "fee_pressure": fee_pressure,
                    "energy_price": energy_price,
                    "resilience_score": resilience_score,
                }
            )

        return points

    def run(self) -> dict:
        self.rng.seed(self.inputs.random_seed)
        terminal = [self._run_path()[-1] for _ in range(self.inputs.iterations)]
        finals = sorted(point["value"] for point in terminal)
        resilience = [point["resilience_score"] for point in terminal]

        return {
            "inputs": asdict(self.inputs),
            "method": "directional_network_regime_proxy",
            "summary": {
                "p10_final_value": _percentile(finals, 0.10),
                "p50_final_value": _percentile(finals, 0.50),
                "p90_final_value": _percentile(finals, 0.90),
                "mean_final_value": statistics.fmean(finals),
                "mean_resilience_score": statistics.fmean(resilience),
            },
        }


def build_network_inputs_for_scenario(
    scenario_inputs: SimulationInputs,
    iterations: int,
    seed: int,
) -> NetworkInputs:
    return NetworkInputs(
        start_value=scenario_inputs.start_value,
        power_growth_mean=scenario_inputs.power_growth,
        power_growth_std=max(0.015, abs(scenario_inputs.power_growth) * 0.25),
        efficiency_improvement_mean=scenario_inputs.efficiency_improvement,
        efficiency_improvement_std=max(0.01, abs(scenario_inputs.efficiency_improvement) * 0.25),
        difficulty_growth_mean=max(0.02, scenario_inputs.power_growth * 0.73),
        difficulty_growth_std=0.03,
        fee_pressure_mean=0.03,
        fee_pressure_std=0.02,
        energy_price_mean=0.05,
        energy_price_std=0.015,
        lag_start=scenario_inputs.lag_start,
        lag_decay=scenario_inputs.lag_decay,
        start_year=scenario_inputs.start_year,
        projection_start_year=scenario_inputs.projection_start_year,
        contraction_interval=scenario_inputs.contraction_interval,
        contraction_severity=scenario_inputs.contraction_severity,
        contraction_decay=scenario_inputs.contraction_decay,
        years=scenario_inputs.end_year - scenario_inputs.start_year,
        iterations=iterations,
        random_seed=seed,
    )


def run_scenario_matrix(inputs: SimulationInputs, iterations: int) -> dict:
    scenarios = build_default_scenarios(inputs)
    matrix: list[dict] = []
    for idx, scenario in enumerate(scenarios):
        scenario_inputs = SimulationInputs(
            start_value=inputs.start_value,
            power_growth=scenario.power_growth,
            efficiency_improvement=scenario.efficiency_improvement,
            lag_start=scenario.lag_start,
            lag_decay=scenario.lag_decay,
            start_year=inputs.start_year,
            end_year=inputs.end_year,
            projection_start_year=inputs.projection_start_year,
            contraction_interval=inputs.contraction_interval,
            contraction_severity=inputs.contraction_severity,
            contraction_decay=inputs.contraction_decay,
        )
        series = build_price_series(scenario_inputs)
        overlay = build_monte_carlo_overlay(
            scenario_inputs,
            iterations=iterations,
            seed=42 + idx,
        )
        network = NetworkRegimeSimulator(
            build_network_inputs_for_scenario(
                scenario_inputs,
                iterations=max(250, iterations * 2),
                seed=84 + idx,
            )
        ).run()
        matrix.append(
            {
                "name": scenario.name,
                "inputs": asdict(scenario_inputs),
                "growth_ratio": float(series["growth_ratio"]),
                "final_pei_multiplier": float(series["pei_multiplier"][-1]),
                "final_lag_factor": float(series["lag_factor"][-1]),
                "final_value": float(series["raw_values"][-1]),
                "unlagged_final_value": float(series["unlagged_values"][-1]),
                "p10_final": float(overlay["p10"][-1]),
                "p50_final": float(overlay["p50"][-1]),
                "p90_final": float(overlay["p90"][-1]),
                "network_regime": network,
            }
        )
    return {"scenarios": matrix}


def build_summary_text(matrix: dict) -> str:
    scenarios = matrix["scenarios"]
    ranked = sorted(scenarios, key=lambda item: item["final_value"], reverse=True)
    leader = ranked[0]
    trailer = ranked[-1]
    lines = [
        "Power Efficiency Theory 21.0 analytical summary",
        (
            f"Top lag-adjusted case: {leader['name']} -> ${leader['final_value']:,.0f} "
            f"| PEI {leader['final_pei_multiplier']:.2f}x | Monte Carlo P50 ${leader['p50_final']:,.0f} "
            f"| network proxy P50 ${leader['network_regime']['summary']['p50_final_value']:,.0f}"
        ),
        (
            f"Lowest lag-adjusted case: {trailer['name']} -> ${trailer['final_value']:,.0f} "
            f"| PEI {trailer['final_pei_multiplier']:.2f}x | Monte Carlo P50 ${trailer['p50_final']:,.0f} "
            f"| network proxy P50 ${trailer['network_regime']['summary']['p50_final_value']:,.0f}"
        ),
        "Scenario table:",
    ]
    for item in ranked:
        net = item["network_regime"]["summary"]
        lines.append(
            "- {name}: PEI={pei:.2f}x, lag={lag:.3f}, unlagged=${unlagged:,.0f}, "
            "lag_adjusted=${final:,.0f}, MC P10/P50/P90=${p10:,.0f}/${p50:,.0f}/${p90:,.0f}, "
            "network P50=${np50:,.0f}, resilience_proxy={resilience:.4f}".format(
                name=item["name"],
                pei=item["final_pei_multiplier"],
                lag=item["final_lag_factor"],
                unlagged=item["unlagged_final_value"],
                final=item["final_value"],
                p10=item["p10_final"],
                p50=item["p50_final"],
                p90=item["p90_final"],
                np50=net["p50_final_value"],
                resilience=net["mean_resilience_score"],
            )
        )
    return "\n".join(lines)


def run_headless_validation(iterations: int = 1000) -> dict:
    inputs = SimulationInputs()
    series = build_price_series(inputs)
    overlay = build_monte_carlo_overlay(inputs, iterations=iterations)
    matrix = run_scenario_matrix(inputs, iterations=iterations)
    summary_text = build_summary_text(matrix)

    result = {
        "version": "21.0",
        "model_role": "research_scenario_model_not_price_forecast",
        "inputs": asdict(inputs),
        "deterministic": {
            "growth_ratio": float(series["growth_ratio"]),
            "final_pei_multiplier": float(series["pei_multiplier"][-1]),
            "final_lag_factor": float(series["lag_factor"][-1]),
            "unlagged_final_value": float(series["unlagged_values"][-1]),
            "lag_adjusted_final_value": float(series["raw_values"][-1]),
        },
        "monte_carlo": {
            "iterations": iterations,
            "method": overlay["method"],
            "p10_final": float(overlay["p10"][-1]),
            "p50_final": float(overlay["p50"][-1]),
            "p90_final": float(overlay["p90"][-1]),
        },
        "scenario_matrix": matrix,
        "summary_text": summary_text,
        "gui_available": GUI_AVAILABLE,
        "gui_import_error": GUI_IMPORT_ERROR,
    }

    (Path(__file__).resolve().parent / "power_efficiency_21_0_validation.json").write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )
    (Path(__file__).resolve().parent / "power_efficiency_21_0_summary.txt").write_text(summary_text + "\n", encoding="utf-8")
    return result


if GUI_AVAILABLE:
    class LexiconPanel(tk.Frame):
        """Compact bottom-left reference; search never changes simulation inputs."""
        def __init__(self, parent, bg, fg, muted, width=340):
            super().__init__(parent, bg=bg)
            self.matches = []
            self.query = tk.StringVar()
            tk.Label(self, text="PEI / BITCOIN MINING LEXICON", bg=bg, fg=fg, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(12, 4))
            tk.Label(self, text="Search technical terms or read the short definitions below.", bg=bg, fg=muted, wraplength=width, justify="left").pack(anchor="w")
            entry = tk.Entry(self, textvariable=self.query, bg="#111111", fg=fg, insertbackground=fg, relief="flat")
            entry.pack(fill="x", pady=6, ipady=4)
            self.results = tk.Listbox(self, height=4, bg="#111111", fg=fg, selectbackground="#303030", selectforeground=fg, exportselection=False, relief="flat")
            self.results.pack(fill="x")
            self.definition = tk.Text(self, height=6, bg="#111111", fg=muted, wrap="word", relief="flat", padx=5, pady=5)
            self.definition.pack(fill="x", pady=(4, 8))
            self.definition.configure(state="disabled")
            self.query.trace_add("write", self._search)
            self.results.bind("<<ListboxSelect>>", self._select)
            entry.bind("<Return>", self._first)
            self.show_all = tk.BooleanVar(value=True)
            tk.Checkbutton(self, text="Show all short PEI definitions", variable=self.show_all, command=self._toggle, bg=bg, fg=fg, selectcolor="#111111", activebackground=bg, activeforeground=fg).pack(anchor="w")
            self.glossary = tk.Frame(self, bg=bg)
            for term, definition in PEI_DEFINITIONS.items():
                tk.Label(self.glossary, text=term, bg=bg, fg=fg, font=("Segoe UI", 9, "bold"), wraplength=width, justify="left").pack(anchor="w", pady=(6, 0))
                tk.Label(self.glossary, text=definition, bg=bg, fg=muted, wraplength=width, justify="left").pack(anchor="w")
            self.glossary.pack(fill="x")
            self.source = tk.Label(self, text="PEI definitions: foundational equations and simulator reference (Lexicon repository, pinned snapshot). Mining entries: lexicon19.py; source definitions may require review.", bg=bg, fg=muted, wraplength=width, justify="left")
            self.source.pack(anchor="w", pady=(8, 12))
            self._search()

        def _toggle(self):
            if self.show_all.get():
                self.glossary.pack(fill="x", before=self.source)
            else:
                self.glossary.pack_forget()

        def _display(self, value):
            self.definition.configure(state="normal")
            self.definition.delete("1.0", "end")
            self.definition.insert("1.0", value)
            self.definition.configure(state="disabled")

        def _search(self, *_):
            self.matches = lexicon_search(self.query.get())
            self.results.delete(0, "end")
            for term, _, source in self.matches:
                self.results.insert("end", f"{term}  [{source}]")
            if self.matches:
                self._first()
            else:
                self._display("Type a term, e.g. lag, J/TH, ASIC or difficulty." if not self.query.get().strip() else "No matching term.")

        def _first(self, *_):
            if self.matches:
                self.results.selection_clear(0, "end")
                self.results.selection_set(0)
                self._select()

        def _select(self, *_):
            selection = self.results.curselection()
            if selection and selection[0] < len(self.matches):
                term, definition, source = self.matches[selection[0]]
                self._display(f"{term} — {source}\n\n{definition}")


    class ScrollableSidebar(tk.Frame):
        def __init__(self, parent: tk.Widget, bg: str, width: int = 430) -> None:
            super().__init__(parent, bg=bg, width=width)
            self.pack_propagate(False)
            self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, width=width)
            self.scrollbar = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
            self.inner = tk.Frame(self.canvas, bg=bg)
            self.inner.bind(
                "<Configure>",
                lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
            )
            self.window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
            self.canvas.configure(yscrollcommand=self.scrollbar.set)
            self.canvas.bind(
                "<Configure>",
                lambda e: self.canvas.itemconfigure(self.window_id, width=e.width),
            )
            self.canvas.pack(side="left", fill="both", expand=True)
            self.scrollbar.pack(side="right", fill="y")
            self.canvas.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
            self.canvas.bind_all("<Button-4>", self._on_linux_wheel, add="+")
            self.canvas.bind_all("<Button-5>", self._on_linux_wheel, add="+")

        def _pointer_inside(self) -> bool:
            x_root, y_root = self.winfo_pointerxy()
            widget = self.winfo_containing(x_root, y_root)
            while widget is not None:
                if widget is self:
                    return True
                widget = widget.master
            return False

        def _on_mousewheel(self, event: tk.Event) -> None:
            if self._pointer_inside():
                self.canvas.yview_scroll(int(-event.delta / 120), "units")

        def _on_linux_wheel(self, event: tk.Event) -> None:
            if not self._pointer_inside():
                return
            self.canvas.yview_scroll(-1 if event.num == 4 else 1, "units")


    class PowerEfficiencySimulator:
        def __init__(self, root: tk.Tk) -> None:
            self.root = root
            self.root.title("Power Efficiency Theory Simulator 21.0 | BitcoinVersus.Tech")
            self.root.geometry("1560x980")
            self.root.minsize(1240, 780)

            self.colors = {
                "bg": "#050505",
                "panel": "#0b0b0b",
                "panel_alt": "#111111",
                "text": "#f4f4f4",
                "muted": "#a5a5a5",
                "green": "#39ff14",
                "white": "#f4f4f4",
                "amber": "#ffb347",
                "cyan": "#67e8f9",
                "band": "#2b6cb0",
                "red": "#ff6b6b",
            }
            self.root.configure(bg=self.colors["bg"])

            self.inputs = SimulationInputs()
            self.iterations = 1000
            self.benchmark_year: int | None = None
            self.benchmark_value: float | None = None
            self.vars: dict[str, tk.StringVar] = {}

            self._build_ui()
            self._set_defaults()
            self.refresh_outputs()

        def _build_ui(self) -> None:
            shell = tk.Frame(self.root, bg=self.colors["bg"])
            shell.pack(fill="both", expand=True, padx=12, pady=12)

            self.sidebar = ScrollableSidebar(shell, bg=self.colors["panel"], width=390)
            self.sidebar.pack(side="left", fill="y", padx=(0, 12))

            main = tk.Frame(shell, bg=self.colors["bg"])
            main.pack(side="right", fill="both", expand=True)

            self._build_controls(self.sidebar.inner)

            header = tk.Frame(main, bg=self.colors["panel"])
            header.pack(fill="x", pady=(0, 10))
            tk.Label(
                header,
                text="Power Efficiency Theory",
                font=("Segoe UI", 20, "bold"),
                fg=self.colors["green"],
                bg=self.colors["panel"],
            ).pack(anchor="w", padx=16, pady=(12, 0))
            tk.Label(
                header,
                text="Value projection, uncertainty band, and PEI driver decomposition",
                font=("Segoe UI", 10),
                fg=self.colors["muted"],
                bg=self.colors["panel"],
            ).pack(anchor="w", padx=16, pady=(2, 12))

            self.figure = Figure(figsize=(10.8, 7.0), dpi=100, facecolor=self.colors["bg"])
            self.ax_value = self.figure.add_subplot(211)
            self.ax_drivers = self.figure.add_subplot(212)
            self.figure.subplots_adjust(left=0.09, right=0.94, top=0.94, bottom=0.09, hspace=0.30)

            self.canvas = FigureCanvasTkAgg(self.figure, master=main)
            self.canvas.get_tk_widget().pack(fill="both", expand=True)

            self.summary = tk.Text(
                main,
                height=8,
                bg=self.colors["panel"],
                fg=self.colors["text"],
                insertbackground=self.colors["green"],
                wrap="word",
                relief="flat",
                padx=10,
                pady=8,
                font=("Consolas", 9),
            )
            self.summary.pack(fill="x", pady=(10, 0))

        def _build_controls(self, parent: tk.Widget) -> None:
            tk.Label(
                parent,
                text="MODEL INPUTS",
                fg=self.colors["green"],
                bg=self.colors["panel"],
                font=("Segoe UI", 12, "bold"),
            ).pack(anchor="w", padx=14, pady=(16, 8))

            fields = [
                ("Base value ($)", "start_value"),
                ("Power growth (%)", "power_growth"),
                ("Efficiency gain (%)", "efficiency_improvement"),
                ("Initial lag (%)", "lag_start"),
                ("Lag decay (%)", "lag_decay"),
                ("Lag begins year", "projection_start_year"),
                ("Shock interval (yr)", "contraction_interval"),
                ("First shock (%)", "contraction_severity"),
                ("Shock decay (%)", "contraction_decay"),
                ("Start year", "start_year"),
                ("End year", "end_year"),
                ("Monte Carlo paths", "iterations"),
            ]
            for label, key in fields:
                row = tk.Frame(parent, bg=self.colors["panel"])
                row.pack(fill="x", padx=14, pady=4)
                tk.Label(
                    row,
                    text=label,
                    width=20,
                    anchor="w",
                    fg=self.colors["text"],
                    bg=self.colors["panel"],
                    font=("Segoe UI", 9),
                ).pack(side="left")
                var = tk.StringVar()
                tk.Entry(
                    row,
                    textvariable=var,
                    width=16,
                    bg=self.colors["panel_alt"],
                    fg=self.colors["green"],
                    insertbackground=self.colors["green"],
                    relief="flat",
                ).pack(side="right", ipady=4)
                self.vars[key] = var

            tk.Label(
                parent,
                text="OPTIONAL OBSERVED BENCHMARK",
                fg=self.colors["green"],
                bg=self.colors["panel"],
                font=("Segoe UI", 10, "bold"),
            ).pack(anchor="w", padx=14, pady=(18, 8))

            for label, key in [
                ("Benchmark year", "benchmark_year"),
                ("Observed value ($)", "benchmark_value"),
            ]:
                row = tk.Frame(parent, bg=self.colors["panel"])
                row.pack(fill="x", padx=14, pady=4)
                tk.Label(
                    row,
                    text=label,
                    width=20,
                    anchor="w",
                    fg=self.colors["text"],
                    bg=self.colors["panel"],
                    font=("Segoe UI", 9),
                ).pack(side="left")
                var = tk.StringVar()
                tk.Entry(
                    row,
                    textvariable=var,
                    width=16,
                    bg=self.colors["panel_alt"],
                    fg=self.colors["green"],
                    insertbackground=self.colors["green"],
                    relief="flat",
                ).pack(side="right", ipady=4)
                self.vars[key] = var

            buttons = tk.Frame(parent, bg=self.colors["panel"])
            buttons.pack(fill="x", padx=14, pady=(16, 8))
            tk.Button(
                buttons,
                text="Run model",
                command=self.apply_inputs,
                bg=self.colors["green"],
                fg="#000000",
                activebackground="#7dff63",
                relief="flat",
                font=("Segoe UI", 9, "bold"),
                padx=12,
                pady=6,
            ).pack(side="left")
            tk.Button(
                buttons,
                text="Reset",
                command=self._reset_and_refresh,
                bg=self.colors["panel_alt"],
                fg=self.colors["white"],
                activeforeground=self.colors["green"],
                relief="flat",
                padx=12,
                pady=6,
            ).pack(side="left", padx=(8, 0))

            note = (
                "PEI combines performance growth and energy-efficiency improvement. "
                "Lag starts in the selected projection year; optional shocks recur and weaken. The Monte Carlo and network-regime "
                "layers are research scenario tools, not a price forecast or miner P&L."
            )
            tk.Label(
                parent,
                text=note,
                fg=self.colors["muted"],
                bg=self.colors["panel"],
                justify="left",
                wraplength=345,
                font=("Segoe UI", 9),
            ).pack(anchor="w", padx=14, pady=(12, 18))

            self.lexicon = LexiconPanel(parent, self.colors["panel"], self.colors["green"], self.colors["muted"], 345)
            self.lexicon.pack(fill="x", padx=14, pady=(0, 12))

        def _set_defaults(self) -> None:
            defaults = {
                "start_value": "75000",
                "power_growth": "15",
                "efficiency_improvement": "7",
                "lag_start": "50",
                "lag_decay": "10",
                "projection_start_year": str(date.today().year + 1),
                "contraction_interval": "7",
                "contraction_severity": "0",
                "contraction_decay": "15",
                "start_year": "2025",
                "end_year": "2040",
                "iterations": "1000",
                "benchmark_year": "",
                "benchmark_value": "",
            }
            for key, value in defaults.items():
                self.vars[key].set(value)

        def _reset_and_refresh(self) -> None:
            self._set_defaults()
            self.apply_inputs()

        def apply_inputs(self) -> None:
            try:
                candidate = SimulationInputs(
                    start_value=float(self.vars["start_value"].get()),
                    power_growth=float(self.vars["power_growth"].get()) / 100.0,
                    efficiency_improvement=float(self.vars["efficiency_improvement"].get()) / 100.0,
                    lag_start=float(self.vars["lag_start"].get()) / 100.0,
                    lag_decay=float(self.vars["lag_decay"].get()) / 100.0,
                    projection_start_year=int(self.vars["projection_start_year"].get()),
                    contraction_interval=int(self.vars["contraction_interval"].get()),
                    contraction_severity=float(self.vars["contraction_severity"].get()) / 100.0,
                    contraction_decay=float(self.vars["contraction_decay"].get()) / 100.0,
                    start_year=int(self.vars["start_year"].get()),
                    end_year=int(self.vars["end_year"].get()),
                )
                validate_simulation_inputs(candidate)
                iterations = int(self.vars["iterations"].get())
                if iterations < 25 or iterations > 50000:
                    raise ValueError("Monte Carlo paths must be between 25 and 50,000.")

                benchmark_year_text = self.vars["benchmark_year"].get().strip()
                benchmark_value_text = self.vars["benchmark_value"].get().strip()
                benchmark_year = int(benchmark_year_text) if benchmark_year_text else None
                benchmark_value = float(benchmark_value_text) if benchmark_value_text else None
                if (benchmark_year is None) != (benchmark_value is None):
                    raise ValueError("Enter both benchmark year and observed value, or leave both blank.")
                if benchmark_value is not None and benchmark_value <= 0:
                    raise ValueError("Observed benchmark value must be greater than zero.")

                self.inputs = candidate
                self.iterations = iterations
                self.benchmark_year = benchmark_year
                self.benchmark_value = benchmark_value
                self.refresh_outputs()
            except Exception as exc:
                messagebox.showerror("Invalid input", str(exc))

        def refresh_outputs(self) -> None:
            self.data = build_price_series(self.inputs)
            self.monte_carlo = build_monte_carlo_overlay(
                self.inputs,
                iterations=self.iterations,
                seed=42,
            )
            self.scenario_matrix = run_scenario_matrix(
                self.inputs,
                iterations=min(self.iterations, 3000),
            )
            self._draw_chart()
            self._draw_summary()

        def _format_millions(self, value: float, _pos: int) -> str:
            return f"${value:,.1f}M" if abs(value) < 1000 else f"${value / 1000:,.1f}B"

        def _style_axis(self, ax) -> None:
            ax.set_facecolor(self.colors["panel_alt"])
            ax.tick_params(colors=self.colors["muted"])
            ax.xaxis.label.set_color(self.colors["text"])
            ax.yaxis.label.set_color(self.colors["text"])
            ax.title.set_color(self.colors["text"])
            for spine in ax.spines.values():
                spine.set_color("#333333")
            ax.grid(alpha=0.14, color=self.colors["white"])

        def _draw_chart(self) -> None:
            years = self.data["years"]
            deterministic_m = self.data["values_m"]
            unlagged_m = self.data["unlagged_values_m"]
            p10_m = [v / 1e6 for v in self.monte_carlo["p10"]]
            p50_m = [v / 1e6 for v in self.monte_carlo["p50"]]
            p90_m = [v / 1e6 for v in self.monte_carlo["p90"]]

            self.ax_value.clear()
            self.ax_drivers.clear()
            self.figure.patch.set_facecolor(self.colors["bg"])

            self.ax_value.fill_between(
                years,
                p10_m,
                p90_m,
                color=self.colors["band"],
                alpha=0.20,
                label="Pathwise Monte Carlo P10–P90",
            )
            self.ax_value.plot(
                years,
                p50_m,
                color=self.colors["cyan"],
                linewidth=1.8,
                linestyle=":",
                label="Monte Carlo P50",
            )
            self.ax_value.plot(
                years,
                unlagged_m,
                color=self.colors["white"],
                linewidth=1.8,
                linestyle="--",
                label="Unlagged PEI value",
            )
            self.ax_value.plot(
                years,
                deterministic_m,
                color=self.colors["green"],
                linewidth=2.8,
                label="Lag/shock-adjusted PEI value",
            )
            self.ax_value.fill_between(
                years,
                deterministic_m,
                unlagged_m,
                color=self.colors["green"],
                alpha=0.06,
                label="Lag / shock gap",
            )

            if self.benchmark_year is not None and self.benchmark_value is not None:
                self.ax_value.scatter(
                    [self.benchmark_year],
                    [self.benchmark_value / 1e6],
                    s=75,
                    edgecolors=self.colors["green"],
                    facecolors=self.colors["bg"],
                    linewidths=2.0,
                    zorder=5,
                    label="Observed benchmark",
                )

            self.ax_value.set_title("PEI value projection and uncertainty")
            self.ax_value.set_xlabel("Year")
            self.ax_value.set_ylabel("Modeled value")
            self.ax_value.yaxis.set_major_formatter(FuncFormatter(self._format_millions))
            self._style_axis(self.ax_value)
            legend = self.ax_value.legend(
                loc="upper left",
                facecolor=self.colors["panel"],
                edgecolor="#333333",
                fontsize=8,
            )
            for text in legend.get_texts():
                text.set_color(self.colors["text"])

            self.ax_drivers.plot(
                years,
                self.data["power_multiplier"],
                color=self.colors["amber"],
                linewidth=2.0,
                label="Power multiplier",
            )
            self.ax_drivers.plot(
                years,
                self.data["efficiency_multiplier"],
                color=self.colors["cyan"],
                linewidth=2.0,
                label="Efficiency multiplier",
            )
            self.ax_drivers.plot(
                years,
                self.data["pei_multiplier"],
                color=self.colors["green"],
                linewidth=2.6,
                label="Combined PEI multiplier",
            )
            self.ax_drivers.set_title("PEI driver decomposition")
            self.ax_drivers.set_xlabel("Year")
            self.ax_drivers.set_ylabel("Multiplier (×)")
            self._style_axis(self.ax_drivers)

            lag_axis = self.ax_drivers.twinx()
            lag_axis.plot(
                years,
                self.data["lag_factor"],
                color=self.colors["white"],
                linewidth=1.4,
                linestyle="--",
                alpha=0.70,
                label="Lag factor",
            )
            lag_axis.set_ylabel("Lag factor", color=self.colors["muted"])
            lag_axis.tick_params(colors=self.colors["muted"])
            lag_axis.set_ylim(0.0, 1.05)
            for spine in lag_axis.spines.values():
                spine.set_color("#333333")

            lines1, labels1 = self.ax_drivers.get_legend_handles_labels()
            lines2, labels2 = lag_axis.get_legend_handles_labels()
            legend2 = self.ax_drivers.legend(
                lines1 + lines2,
                labels1 + labels2,
                loc="upper left",
                facecolor=self.colors["panel"],
                edgecolor="#333333",
                fontsize=8,
            )
            for text in legend2.get_texts():
                text.set_color(self.colors["text"])

            self.canvas.draw_idle()

        def _draw_summary(self) -> None:
            final_value = self.data["raw_values"][-1]
            final_unlagged = self.data["unlagged_values"][-1]
            pei = self.data["pei_multiplier"][-1]
            p10 = self.monte_carlo["p10"][-1]
            p50 = self.monte_carlo["p50"][-1]
            p90 = self.monte_carlo["p90"][-1]

            lines = [
                f"PEI multiplier: {pei:.3f}x",
                f"Unlagged PEI value: ${final_unlagged:,.0f}",
                f"Lag-adjusted PEI value: ${final_value:,.0f}",
                f"Pathwise Monte Carlo P10/P50/P90: ${p10:,.0f} / ${p50:,.0f} / ${p90:,.0f}",
            ]
            if self.benchmark_year is not None and self.benchmark_value is not None:
                if self.benchmark_year in self.data["years"]:
                    index = self.data["years"].index(self.benchmark_year)
                    model_value = self.data["raw_values"][index]
                    relative = self.data["unlagged_values"][index]
                    divergence = valuation_divergence(self.benchmark_value, relative)
                    lines.append(f"Valuation divergence ({self.benchmark_year}): {divergence:+.2f}% vs unadjusted relative price ${relative:,.0f}. Annual scenario comparison; not certified PEI-4.")
                    gap = model_value - self.benchmark_value
                    gap_pct = (gap / self.benchmark_value) * 100.0
                    lines.append(
                        f"Observed benchmark gap ({self.benchmark_year}): "
                        f"${gap:,.0f} ({gap_pct:+.1f}%) versus lag-adjusted PEI."
                    )
                else:
                    lines.append("Observed benchmark is outside the modeled year range.")

            lines.append("")
            lines.append("Research scenario model only; network-regime outputs are directional proxies, not a miner P&L or financial forecast.")

            self.summary.configure(state="normal")
            self.summary.delete("1.0", "end")
            self.summary.insert("1.0", "\n".join(lines))
            self.summary.configure(state="disabled")


    class QuickSimulator:
        def __init__(self, root: tk.Tk) -> None:
            self.root = root
            self.root.title("Power Efficiency Theory Simulator 21.0 | BitcoinVersus.Tech")
            self.root.geometry("1250x800")
            self.root.minsize(850, 600)
            self.root.configure(bg="#050505")
            self.bg = "#050505"
            self.panel = "#0b0b0b"
            self.panel_2 = "#101010"
            self.border = "#1c1c1c"
            self.neon = "#39ff14"
            self.muted = "#9cff8a"
            self.default_line = "#00ff37"
            self.monte_color = "#00e5ff"
            self.inputs: dict[str, tk.StringVar] = {}
            self.monte_enabled = tk.BooleanVar(value=True)
            self.monte_iterations = tk.StringVar(value="250")
            self.quick_noise = tk.BooleanVar(value=False)
            self.last_result = None
            self.results_text = tk.StringVar(value="Run a simulation to generate a chart explanation here.")
            self._build_layout()
            self._build_chart()
            self._set_defaults()
            self.calculate()

        def _build_layout(self) -> None:
            self.root.grid_columnconfigure(0, weight=0)
            self.root.grid_columnconfigure(1, weight=1)
            self.root.grid_rowconfigure(0, weight=1)
            self.sidebar = ScrollableSidebar(self.root, bg=self.bg, width=420)
            self.sidebar.grid(row=0, column=0, sticky="nsw")
            self.control_frame = self.sidebar.inner
            self.chart_shell = tk.Frame(self.root, bg=self.bg, padx=12, pady=12)
            self.chart_shell.grid(row=0, column=1, sticky="nsew")
            self.chart_shell.grid_columnconfigure(0, weight=1)
            self.chart_shell.grid_rowconfigure(0, weight=1)
            self._build_controls()

        def _build_controls(self) -> None:
            fields = [("Base value ($)", "start_value"), ("Power Growth (%)", "power_growth"), ("Efficiency Gain (%)", "efficiency_improvement"), ("Initial Lag (%)", "lag_start"), ("Lag Decay (%)", "lag_decay"), ("First forecast year", "projection_start_year"), ("Shock interval (yr)", "contraction_interval"), ("First shock (%)", "contraction_severity"), ("Shock decay (%)", "contraction_decay"), ("Start Year", "start_year"), ("End Year", "end_year")]
            for label_text, key in fields:
                row = tk.Frame(self.control_frame, bg=self.bg)
                row.pack(fill="x", pady=4, padx=14)
                tk.Label(row, text=label_text, bg=self.bg, fg=self.neon, width=20, anchor="w").pack(side="left")
                var = tk.StringVar()
                tk.Entry(row, textvariable=var, bg=self.panel_2, fg=self.neon, insertbackground=self.neon, width=20).pack(side="left")
                self.inputs[key] = var
            monte_row = tk.Frame(self.control_frame, bg=self.bg)
            monte_row.pack(fill="x", pady=8, padx=14)
            tk.Checkbutton(monte_row, text="Enable Monte Carlo", variable=self.monte_enabled, bg=self.bg, fg=self.neon, selectcolor=self.panel_2).pack(side="left")
            tk.Entry(monte_row, textvariable=self.monte_iterations, bg=self.panel_2, fg=self.neon, insertbackground=self.neon, width=10).pack(side="left", padx=(8, 0))
            tk.Checkbutton(self.control_frame, text="V7 noise sensitivity (optional)", variable=self.quick_noise, bg=self.bg, fg=self.neon, selectcolor=self.panel_2).pack(anchor="w", padx=14)
            tk.Label(self.control_frame, text="Advanced: --advanced. Base value is manually entered; PEI-4 requires a verified 48-month minimum and matched endpoints. Scenarios are not price forecasts.", bg=self.bg, fg=self.muted, wraplength=360, justify="left").pack(anchor="w", padx=14, pady=6)
            button_row = tk.Frame(self.control_frame, bg=self.bg)
            button_row.pack(fill="x", pady=10, padx=14)
            tk.Button(button_row, text="Calculate", command=self.calculate, bg=self.neon, fg="#000000").pack(side="left")
            tk.Button(button_row, text="Export Results", command=self.save_validation, bg=self.panel, fg=self.neon).pack(side="left", padx=(8, 0))
            tk.Label(self.control_frame, textvariable=self.results_text, bg=self.bg, fg=self.muted, justify="left", wraplength=360).pack(anchor="w", padx=14, pady=(10, 0))

            self.lexicon = LexiconPanel(self.control_frame, self.bg, self.neon, self.muted, 360)
            self.lexicon.pack(fill="x", padx=14, pady=(6, 12))

        def _build_chart(self) -> None:
            self.figure = Figure(figsize=(8.4, 5.0), dpi=125, facecolor=self.panel)
            self.ax = self.figure.add_subplot(111)
            self.ax.set_facecolor(self.panel)
            self.canvas = FigureCanvasTkAgg(self.figure, master=self.chart_shell)
            self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")

        def _set_defaults(self) -> None:
            defaults = {key: str(value * 100 if key in {"power_growth", "efficiency_improvement", "lag_start", "lag_decay", "contraction_severity", "contraction_decay"} else value) for key, value in asdict(SimulationInputs()).items()}
            for key, value in defaults.items():
                self.inputs[key].set(value)

        def _collect_inputs(self) -> SimulationInputs:
            percent_fields = {"power_growth", "efficiency_improvement", "lag_start", "lag_decay", "contraction_severity", "contraction_decay"}
            values = {}
            for key, var in self.inputs.items():
                value = var.get()
                values[key] = float(value) / 100 if key in percent_fields else (float(value) if key == "start_value" else int(value))
            return SimulationInputs(**values)

        def calculate(self) -> None:
            try:
                inputs = self._collect_inputs()
                series = build_price_series(inputs)
                overlay = None
                if self.monte_enabled.get():
                    iterations = int(self.monte_iterations.get())
                    overlay = (build_quick_noise_overlay(series, iterations) if self.quick_noise.get() else build_monte_carlo_overlay(inputs, iterations))
                self.last_result = {"version": "21.0", "inputs": asdict(inputs), "series": series, "monte_carlo": overlay, "model_role": "research_scenario_not_price_forecast"}
            except Exception as exc:
                messagebox.showerror("Invalid Input", str(exc))
                return
            self.ax.clear()
            self.ax.set_facecolor(self.panel)
            self.ax.plot(series["years"], series["unlagged_values_m"], color="#eeeeee", linewidth=1.6, linestyle="--", label="Unlagged PEI")
            self.ax.plot(series["years"], series["values_m"], color=self.default_line, linewidth=2.8, label="Lag/shock-adjusted PEI")
            self.ax.axvline(inputs.projection_start_year, color="#888888", linestyle=":", label="Lag begins")
            summary = f"Final deterministic value: ${series['raw_values'][-1]:,.0f}. Growth ratio: {series['growth_ratio']:.4f}."
            if overlay is not None:
                self.ax.plot(overlay["years"], [v / 1e6 for v in overlay["p50"]], color=self.monte_color, linewidth=2.2, linestyle="--", label="Monte Carlo P50")
                self.ax.fill_between(overlay["years"], [v / 1e6 for v in overlay["p10"]], [v / 1e6 for v in overlay["p90"]], color=self.monte_color, alpha=0.08, label="P10–P90 scenario band")
                summary += f" Monte Carlo P50: ${overlay['p50'][-1]:,.0f}; P10: ${overlay['p10'][-1]:,.0f}; P90: ${overlay['p90'][-1]:,.0f}."
            self.ax.set_title("Power Efficiency Theory 21.0", color=self.neon)
            self.ax.set_xlabel("Year", color=self.neon)
            self.ax.set_ylabel("Millions USD", color=self.neon)
            self.ax.tick_params(colors=self.neon)
            for spine in self.ax.spines.values():
                spine.set_color(self.neon)
            self.ax.grid(True, color=self.neon, alpha=0.10)
            legend = self.ax.legend(facecolor=self.panel, edgecolor=self.neon)
            for text in legend.get_texts():
                text.set_color(self.neon)
            self.canvas.draw_idle()
            self.results_text.set(summary)

        def save_validation(self) -> None:
            if self.last_result is None:
                messagebox.showerror("No results", "Calculate a valid scenario first.")
                return
            path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")], initialfile="pei_v21_scenario.json")
            if path:
                try:
                    Path(path).write_text(json.dumps(self.last_result, indent=2, allow_nan=False), encoding="utf-8")
                except (OSError, ValueError) as exc:
                    messagebox.showerror("Export failed", str(exc))
                else:
                    messagebox.showinfo("Export complete", "Saved the last calculated scenario, not default inputs.")

    def launch_gui(advanced: bool = False) -> None:
        root = tk.Tk()
        (PowerEfficiencySimulator if advanced else QuickSimulator)(root)
        root.mainloop()
else:
    def launch_gui(advanced: bool = False) -> None:
        raise SystemExit(f"GUI unavailable: {GUI_IMPORT_ERROR}. Run --validate for headless testing.")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Power Efficiency Theory Simulator 21.0")
    parser.add_argument("--advanced", action="store_true", help="Open the full research GUI")
    parser.add_argument("--validate", action="store_true", help="Run headless validation and exit")
    parser.add_argument("--audit", action="store_true", help="Run the separate repository audit")
    parser.add_argument("--repo", default=None, help="Repository path for --audit")
    parser.add_argument("--iterations", type=int, default=1000, help="Monte Carlo paths for validation")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.audit:
        from audit_pei_repository import main as audit_main
        return audit_main(["--repo", args.repo] if args.repo else [])
    if args.repo:
        raise SystemExit("--repo requires --audit")
    if args.validate:
        result = run_headless_validation(iterations=args.iterations)
        print(result["summary_text"])
        print(json.dumps(result, indent=2))
        return 0

    launch_gui(advanced=args.advanced)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
