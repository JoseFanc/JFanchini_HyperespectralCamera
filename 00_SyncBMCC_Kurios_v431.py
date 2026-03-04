from KURIOS_COMMAND_LIB import *
import sounddevice as sd
import numpy as np
import time
import tkinter as tk
from tkinter import ttk, messagebox

sd.default.device = None, 2  # define la (entrada, salida) a utilizar
sd.default.latency = 'low'

class KuriosApp:
    def __init__(self, root):
        self.root = root
        self.root.title("HyperCam By JoseFanc")
        self.root.geometry("400x300")
        
        self.create_widgets()
        
    def create_widgets(self):
        # Crear estilo aún más grande para el botón (50% más)
        style = ttk.Style()
        style.configure("Big.TButton",
                        font=("Helvetica", 24, "bold"),  # Aumentado de 16 a 24
                        padding=30)  # Aumentado de 20 a 30

        # Frame principal
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(expand=True, fill=tk.BOTH)

        # Título
        title_label = ttk.Label(
            main_frame,
            text="HyperCam By JoseFanc",
            font=("Helvetica", 16, "bold")
        )
        title_label.pack(pady=10)

        # Botón para tomar imagen (aún más grande)
        capture_btn = ttk.Button(
            main_frame,
            text="Tomar imagen",
            command=self.capture_image,
            style="Big.TButton",
            width=40  # Aumentado de 30 a 40
        )
        capture_btn.pack(pady=30)

        # Botón para salir
        exit_btn = ttk.Button(
            main_frame,
            text="Salir",
            command=self.root.quit,
            width=20
        )
        exit_btn.pack(pady=10)

        # Etiqueta de estado
        self.status_label = ttk.Label(
            main_frame,
            text="",
            font=("Helvetica", 10)
        )
        self.status_label.pack(pady=10)
    
    def capture_image(self):
        self.status_label.config(text="Tomando imagen...")
        self.root.update()  # Actualizar la interfaz
        
        try:
            self.kurios_operations()
            self.status_label.config(text="Terminado")
        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un error: {str(e)}")
            self.status_label.config(text="Error al tomar imagen")
    
    def play_sound(self, note, octave):
        framerate = 4 * 48000  # Frecuencia de muestreo (44.1 kHz)
        duration = 0.161  # Duración del sonido en segundos

        # Obtener la frecuencia de la nota
        frequency = (octave) * (note)

        # Generar el vector de tiempo
        t = np.linspace(0, duration, int(framerate * duration), endpoint=False)

        # Generar la onda sinusoidal
        wave = np.sin(200 * np.pi * frequency * t)

        # Reproducir el sonido
        sd.play(wave, framerate)
        sd.wait(0)
    
    def kurios_operations(self):
        print("*** Kurios device python example ***")
        try:
            devs = KuriosListDevices()
            print(devs)
            if len(devs) <= 0:
                messagebox.showwarning("Advertencia", "No hay dispositivos conectados")
                return

            kurios_dev = devs[0]
            hdl = self.common_func(kurios_dev[0])
            
            print("---------------------------Device initialize finished-------------------------")
            KuriosSetBandwidthMode(hdl, 1)
            time.sleep(2)
            self.set_main_parameters(hdl)
            print("---------------------------Set main parameters finished-------------------------")

            result = KuriosClose(hdl)
            if result == 0:
                print("Kurios Close successfully!")
            else:
                print("Kurios Close fail", result)
            
        except Exception as ex:
            print("Warning:", ex)
            raise  # Re-lanzamos la excepción para manejarla en capture_image
        print("*** End ***")
    
    def common_func(self, serialNumber):
        hdl = KuriosOpen(serialNumber, 115200, 3)
        if hdl < 0:
            print("Connect ", serialNumber, "fail")
            return -1
        else:
            print("Connect ", serialNumber, "successful")
            
        result = KuriosIsOpen(serialNumber)
        print("KuriosIsOpen ", result)

        id = []
        result = KuriosGetId(hdl, id)
        if result < 0:
            print("KuriosGetId fail ", result)
        else:
            print(id)
            IDString = id
            for s in IDString:
                SN, CN = self.get_device_sn_cn(s)
                print("SN: ", SN, "CN: ", CN)
                if int(SN) >= 212254 and (int(SN) != int(CN)):
                    print("KURIOS optical head SN# and controller CN# do not match.")
        
        DeviceStatus = [0]
        DeviceStatusList = {0: 'initialization', 1: 'warm up', 2: 'ready'}
        result = KuriosGetStatus(hdl, DeviceStatus)
        if result < 0:
            print("Get device status fail", result)
        else:
            print("Get device status:", DeviceStatusList.get(DeviceStatus[0]))         
        
        DeviceTem = [0]
        result = KuriosGetTemperature(hdl, DeviceTem)
        if result < 0:
            print("Get device Temperature fail", result)
        else:
            print("Get device Temperature:", DeviceTem)   

        MaxWavelength = [0]
        MinWavelength = [0]
        result = KuriosGetSpecification(hdl, MaxWavelength, MinWavelength)
        if result < 0:
            print("KuriosGetSpecification fail ", result)
        else:
            print("MaxWavelength: ", MaxWavelength, "MinWavelength: ", MinWavelength)

        SpectrumRange = [0]
        SpectrumRangeList = {0: 'Visible', 1: 'NIR'}
        BandwidthMode = [0]
        BandwidthModeList = {0: 'BLACK', 1: 'WIDE', 2: 'MEDIUM', 3: 'NARROW'}
        result = KuriosGetOpticalHeadType(hdl, SpectrumRange, BandwidthMode)
        if result < 0:
            print("KuriosGetOpticalHeadType fail ", result)
        else:
            print("filterSpectrumRange: ", self.get_device_optical_head_type_number(SpectrumRange[1], SpectrumRangeList), 
                  "availableBandwidthMode: ", self.get_device_optical_head_type_number(BandwidthMode[1], BandwidthModeList))
        
        return hdl
    
    def get_device_optical_head_type_number(self, hex_string, target_dict, max_length=4):
        import re
        try:
            bin_str = bin(ord(hex_string))
        except Exception as e:
            raise Exception('transert hex {0} to bin error! {1}'.format(hex_string, e))

        pattern = re.compile('0b(\d*)')
        bin_val = pattern.findall(bin_str)[0]
        bin_val_reverse = bin_val[::-1]
        
        target_ls = []    
        for t in range(len(bin_val_reverse)):
            if t < max_length and t in target_dict.keys():
                if bin_val_reverse[t] == '1':
                    target_ls.append(target_dict[t])
        return target_ls
    
    def get_device_sn_cn(self, IDStr):
        import re
        SNpattern = re.compile('SN(\d{1,10})')
        SNum = re.findall(SNpattern, IDStr)
        CNpattern = re.compile('CN(\d{1,10})')
        CNum = re.findall(CNpattern, IDStr)
        return SNum[0], CNum[0]
    
    def set_main_parameters(self, hdl):
        print('Iniciando secuencia 420nm a 720nm')
        self.play_sound(4, 4)
        KuriosSetWavelength(hdl, 420) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 430) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 440) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 450) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 460) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 470) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 480) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 490) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 500)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 510) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 520) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 530)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 540) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 550)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 560) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 570) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 580) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 590)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 600) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 610) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 620) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 630) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 640)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 650) 
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 660)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 670)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 680)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 690)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 700)
        self.play_sound(8, 4)
        KuriosSetWavelength(hdl, 710)
        self.play_sound(4, 4)
        KuriosSetWavelength(hdl, 720)

if __name__ == "__main__":
    root = tk.Tk()
    app = KuriosApp(root)
    root.mainloop()