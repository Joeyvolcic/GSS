import pyqtgraph as pg
from pyqtgraph.Qt import QtCore
import serial
from collections import deque
import threading

# Configuration
SERIAL_PORT = 'COM11'
BAUD_RATE = 115200
MAX_POINTS = 1000

# Data storage (thread-safe with deque)
times = deque(maxlen=MAX_POINTS)
values = deque(maxlen=MAX_POINTS)
start_time = None

# Serial port
ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
print(f"Connected to {SERIAL_PORT}")

# Serial reading thread
def read_serial():
    global start_time
    while True:
        if ser.in_waiting > 0:
            try:
                line = ser.readline().decode('utf-8').rstrip()
                parts = line.split(',')
                
                if len(parts) == 4:
                    timestamp_us = int(parts[0])
                    channel = int(parts[1])
                    dec_val = int(parts[3])
                    
                    if start_time is None:
                        start_time = timestamp_us
                    
                    time_sec = (timestamp_us - start_time) / 1_000_000.0
                    
                    # Approximate millivolts from 12-bit raw
                    mv = (dec_val * 2500) / 4095
                    
                    # Add to deque (automatically drops oldest if full)
                    times.append(time_sec)
                    values.append(dec_val)
                    
                    print(f"[{time_sec:8.6f}s] CH{channel}: 0x{dec_val:03X} ({dec_val:4d}) ~{mv:.0f}mV")
            except Exception as e:
                print(f"Serial error: {e}")

# Start serial thread
serial_thread = threading.Thread(target=read_serial, daemon=True)
serial_thread.start()

# Create plot window
app = pg.mkQApp()
win = pg.GraphicsLayoutWidget(show=True, title="ESP32 ADC Live Data")
win.resize(1200, 600)
win.setWindowTitle("ESP32 ADC Monitor")

plot = win.addPlot(title="ADC Continuous Sampling (12-bit)")
plot.setLabel('left', 'Raw ADC Value', units='0-4095')
plot.setLabel('bottom', 'Time', units='seconds')
plot.setYRange(0, 4095)
plot.showGrid(x=True, y=True, alpha=0.3)
curve = plot.plot(pen=pg.mkPen('g', width=2))

# Update plot
def update():
    if len(times) > 0:
        curve.setData(list(times), list(values))
        
        # Auto-scroll x-axis to show recent data
        if len(times) >= MAX_POINTS:
            plot.setXRange(times[0], times[-1], padding=0.02)
        
        # Update title with stats
        latest = values[-1]
        mv = (latest * 2500) / 4095
        plot.setTitle(f"ADC Live - Raw: {latest} | ~{mv:.0f}mV | Samples: {len(values)}")

# Update every 50ms
timer = QtCore.QTimer()
timer.timeout.connect(update)
timer.start(50)

print("Live plotting started!")
print(f"Displaying last {MAX_POINTS} samples")
print("Close window to exit")

try:
    app.exec_()
except KeyboardInterrupt:
    pass
finally:
    ser.close()
    print("Serial port closed")