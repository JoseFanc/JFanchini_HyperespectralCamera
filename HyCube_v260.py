import csv
import rawpy
from tkinter import filedialog, simpledialog, messagebox, Frame, Button, Scale, Label, Canvas 
import numpy as np
import os
import h5py
import matplotlib.pyplot as plt
import soundfile as sf
from matplotlib.patches import Rectangle
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import shutil
from SelecDNGWAV_V021 import DNGProcessor
import tkinter as tk
from scipy.interpolate import PchipInterpolator

from tkinter import Tk, filedialog, Frame, Button, Scale, Label


# en este script NO SE USA  sensibilidad espectral de la camara
def Crear_Hypercube():

    def Separar31DNGporPulso():
        """Función que procesa audio y DNG, retornando e imprimiendo los archivos de salida"""
        # Inicialización
        root = tk.Tk()
        root.withdraw()
        counter = 420
        
        # Paso 1: Selección de archivos
        audio_file = filedialog.askopenfilename(
            title="Select the WAV audio file",
            filetypes=[("Audio WAV", "*.wav")]
        )
        if not audio_file:
            messagebox.showerror("Error", "No se seleccionó ningún archivo de audio.")
            return None

        image_folder = os.path.dirname(audio_file)
        if not any(fname.endswith('.dng') for fname in os.listdir(image_folder)):
            messagebox.showerror("Error", f"No se encontraron imágenes DNG en {image_folder}")
            return None

        output_folder = os.path.join(image_folder, "HyCube_Precompose")
        if not os.path.exists(output_folder):
            os.makedirs(output_folder)

        # Paso 2: Procesamiento de audio
        try:
            audio_data, samplerate = sf.read(audio_file)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo leer el archivo de audio: {str(e)}")
            return None

        interval = int(samplerate / 25) # el 25 es el framerate de la secuencia de imagenes
        
        # Promediar audio
        avg_data = []
        num_samples = len(audio_data)
        for i in range(0, num_samples, interval):
            segment = audio_data[i:i + interval]
            avg_data.append(np.mean(np.abs(segment)))

        # Graficar
        fig, ax = plt.subplots(figsize=(12, 4))
        fig.canvas.manager.set_window_title("Audio Waveform")
        times = np.arange(len(avg_data)) * (interval / samplerate)
        ax.plot(times, avg_data)
        ax.set_xlabel("Time [s]")
        ax.set_ylabel("Average Amplitude")
        ax.set_title("Identify the height at half of the smallest peak and keep it in mind, as it will be used in the next step.")
       
        
        plt.show()

        # Obtener umbral
        threshold = simpledialog.askfloat("threshold", "Enter the threshold value (0–1)", 
                                        minvalue=0, maxvalue=1)
        if threshold is None:
            return None

        # Identificar picos
        peaks = []
        last_peak = -2          #Last peak debe ser igual o mayor a val de lin 86
        for i, value in enumerate(avg_data):
            if value > threshold and (i - last_peak) >= 3: #  aqui se eligue cada cuantos frame es el muestreo, debe ser menos de la mitad de cuadros pro WL, la tablet cambia longitud de onda cada 5 frames
                peaks.append((i, value))
                last_peak = i

        # Paso 3: Copiar y renombrar DNGs
        image_files = [f for f in os.listdir(image_folder) if f.lower().endswith('.dng')]
        num_copied = 0
        black_copied = False  # bandera para copiar solo un Black

        # Crear subcarpeta "black" si no existe
        black_folder = os.path.join(output_folder, "black")
        os.makedirs(black_folder, exist_ok=True)

        for peak_index, _ in peaks:
            # ---- Solo una vez: fotograma anterior al primer pico ----
            if not black_copied:
                frame_number_before = peak_index - 5
                if frame_number_before >= 0:  # evita números negativos
                    frame_filename_before = f"{frame_number_before:06d}.dng"
                    frame_path_before = None

                    for filename in image_files:
                        if filename.lower().endswith('.dng') and filename[-10:] == frame_filename_before:
                            frame_path_before = os.path.join(image_folder, filename)
                            break

                    if frame_path_before and os.path.exists(frame_path_before):
                        # Crear nombre tipo Black_000245.dng
                        black_name = f"Black_{frame_filename_before}"
                        output_path_before = os.path.join(black_folder, black_name)
                        shutil.copy2(frame_path_before, output_path_before)
                        black_copied = True  # ya está hecho
                    else:
                        messagebox.showwarning("Advertencia", f"No se encontró el fotograma anterior {frame_filename_before}")
                else:
                    messagebox.showwarning("Advertencia", "El primer pico está demasiado cerca del inicio del video.")
                    black_copied = True  # evita seguir intentando

            # ---- Fotograma  copiados después del pico ----
            frame_number = peak_index + 4
            frame_filename = f"{frame_number:06d}.dng"

            frame_path = None
            for filename in image_files:
                if filename.lower().endswith('.dng') and filename[-10:] == frame_filename:
                    frame_path = os.path.join(image_folder, filename)
                    break

            if frame_path and os.path.exists(frame_path):
                base_name = os.path.splitext(os.path.basename(frame_path))[0]
                last_six = base_name[-6:] if len(base_name) >= 6 else base_name.zfill(6)
                new_name = f"{counter}_{last_six}.dng"
                output_path = os.path.join(output_folder, new_name)
                
                shutil.copy2(frame_path, output_path)
                num_copied += 1
                counter += 10
            else:
                messagebox.showwarning("Advertencia", f"No se encontró el fotograma {frame_filename}")

        messagebox.showinfo(
            "Finished",
            f"{num_copied} DNG files were copied and renamed.\n"
            f"Prefixes used: from 420_ up to {counter-10}_\n"
            f"Black frame saved in subfolder 'black'"
        )
        
        
        # Obtener y mostrar lista de archivos en output_folder
        output_files = [os.path.join(output_folder, f) for f in os.listdir(output_folder) if f.endswith('.dng')]
        print("\nArchivos en la carpeta de salida:")
        for i, file in enumerate(output_files, 1):
            print(f"{i}. {file}")
        
        return output_files

    
    
    
    
    
    
    
    def procesar_y_guardar_hdf5(archivos_dng):
        global output_hdf5
        output_hdf5 = filedialog.asksaveasfilename(
            title='Save HDF5 file',
            defaultextension='.h5',
            filetypes=[('Archivo HDF5', '*.h5')]
        )

        if output_hdf5:
            # PROCESAR IMAGEN BLACK PRIMERO
            # Obtener la carpeta donde están los archivos DNG
            output_folder = os.path.dirname(archivos_dng[0])
            black_folder = os.path.join(output_folder, "black")
            
            # Buscar el archivo DNG en la carpeta black
            black_dng_file = None
            if os.path.exists(black_folder):
                black_files = [f for f in os.listdir(black_folder) if f.lower().endswith('.dng')]
                if black_files:
                    black_dng_file = os.path.join(black_folder, black_files[0])
                    print(f"\n=== Procesando imagen BLACK: {black_files[0]} ===")
                else:
                    print("ADVERTENCIA: No se encontró archivo DNG en la carpeta 'black'")
            else:
                print("ADVERTENCIA: No existe la carpeta 'black'")
            if black_dng_file and os.path.exists(black_dng_file):
                try:
                    with rawpy.imread(black_dng_file) as raw:

                        mosaic = raw.raw_image_visible.astype(np.float64)
                        pattern = raw.raw_pattern  # valores de 0 a 3 según rawpy / cámara

                        H, W = mosaic.shape

                        # Creamos SIEMPRE imagen RGB (3 canales)
                        rgb_image = np.zeros((H//2, W//2, 3), dtype=np.float64)

                        print("Patrón Bayer detectado:")
                        print(pattern)
                        
                        print("Valores únicos en el patrón:", set(pattern.flatten()))

                        # --- DEMOSAIC MANUAL SEGURO ---
                        for i in range(2):
                            for j in range(2):
                                chan = int(pattern[i, j])

                                # VALIDACIÓN: solo usar canales 0, 1, 2
                                if chan in (0, 1, 2):
                                    rgb_image[:, :, chan] += mosaic[i::2, j::2]
                                else:
                                    print(f"⚠️  Canal inválido en patrón ({chan}). Se ignora.")

                        print("Forma del rgb_image:", rgb_image.shape)
                        print("Cantidad de canales:", rgb_image.shape[2])
                        #  Flip horizontal (izquierda ⇄ derecha)
                        rgb_image = np.flip(rgb_image, axis=1)

                        #  Flip vertical (arriba ⇅ abajo)
                        rgb_image = np.flip(rgb_image, axis=0)
                        # Separación final de canales
                        Red_Chan   = rgb_image[:, :, 0]
                        Green_Chan = rgb_image[:, :, 1]
                        Blue_Chan  = rgb_image[:, :, 2]
                        
                        # Linealización RADIANCIA ees valores linealizados y adc norm son valores del sensor normalizados a 16 bits
                        

                        
                        Bit_Deph = 65536
                        Red_Channel = Red_Chan/Bit_Deph
                        Red_Linealizadox = -6.384269e-04 * Red_Channel**0 + 3.882836e+00 * Red_Channel**1 + 9.123841e+00 * Red_Channel**2 + -3.884917e+01 * Red_Channel**3 + 7.800094e+01 * Red_Channel**4 + -7.321195e+01 * Red_Channel**5 + 2.587917e+01 * Red_Channel**6
                        BLack_R_Lin = Red_Channel 
                        BLack_R_Lin = np.clip(BLack_R_Lin, 1.0259e-5, None)
                        #linealizacion canal VERDE 

                        Green_Channel = Green_Chan/Bit_Deph   # Valor de la variable independiente x
                        Green_Channel = np.clip(Green_Channel, 0.00386734008789062, 0.965) 
                        
                        
                        
                        radiancia = np.array([
                        0.958043632507324, 0.84666811520265, 0.746644333315567, 0.637196469195012, 0.519181257589482,
                        0.323631551244929, 0.185461654680995, 0.127953334688101, 0.0940266386476001, 0.0594359731770137,
                        0.0394097984308848, 0.0243741035947537, 0.0114952384879651, 0.00627558203274415, 0.00368181758166799,
                        0.0018638264453563, 0.00080554484727477, 0.000429866660058618, 0.000316777673256949, 0.000275011854267696,
                        0.000237101341646682, 0.00018717512417799, 0.000162115632784439, 0.000119942864789649,
                        0.000091841965038932, 0.000063826738763063, 0.000036882430922817, 0.000021846736086686
                        ])

                        adc_norm = np.array([
                        0.958043632507324, 0.957167739868164, 0.956091194152832, 0.947243347167968, 0.83707347869873,
                        0.542864151000976, 0.315035247802734, 0.218397064208984, 0.16173168182373, 0.104339065551757,
                        0.0694863510131836, 0.0442330169677734, 0.022803726196289, 0.0141034317016601, 0.00990962982177734,
                        0.00691165924072265, 0.00520278930664062, 0.00458816528320312, 0.00440460205078125,
                        0.00433494567871093, 0.00427070617675781, 0.00417095184326171, 0.0041391372680664,
                        0.00406291961669921, 0.00400611877441406, 0.00395317077636718, 0.0039108657836914,
                        0.00386734008789062
                        ])


                        # ============================================================
                        # 2. Ordenar los puntos por ADC → PCHIP lo requiere
                        # ============================================================
                        idx = np.argsort(adc_norm)
                        adc_sorted = adc_norm[idx]
                        rad_sorted = radiancia[idx]

                        # ============================================================
                        # 3. Construir el interpolador PCHIP
                        # ============================================================
                        pchip = PchipInterpolator(adc_sorted, rad_sorted)

                        #img_norm = 0.004
                        # ============================================================
                        # 4. Función que linealiza una imagen completa normalizada 0–1
                        # ============================================================
                        def linealizar_imagen_pchip(img_norm):
                            """
                            img_norm: imagen 2D o 3D en rango 0–1 (float32 o float64)
                            retorna: imagen linealizada (radiancia)
                            """
                            
                            return pchip(img_norm)

                        Green_Linealizadox = linealizar_imagen_pchip(Green_Channel)
                        BLack_G_Lin = Green_Linealizadox
                        BLack_G_Lin = np.clip(BLack_G_Lin, 1.02e-8, None)
                        #posible problema en las curvas de linealizacion mal puestas, la del sheet deben andar si o si
                        #Linealizacion Canal AZUL 
            
                        Blue_Channel = Blue_Chan/Bit_Deph    # Valor de la variable independiente x
                        Blue_Linealizadox = -7.266818e-03 * Blue_Channel**0 + 4.029331e+00 * Blue_Channel**1 + -8.735383e-01 * Blue_Channel**2 + -3.414697e+01 * Blue_Channel**3 + 4.101048e+02 * Blue_Channel**4 + -1.877658e+03 * Blue_Channel**5 + 4.629160e+03 * Blue_Channel**6 + -6.720881e+03 * Blue_Channel**7 + 5.764003e+03 * Blue_Channel**8 + -2.706965e+03 * Blue_Channel**9 + 5.374341e+02 * Blue_Channel**10
                        BLack_B_Lin = Blue_Channel
                        BLack_B_Lin = np.clip(BLack_B_Lin, 1.0259e-5, None)
                except Exception as e:
                    print(f"ERROR al procesar imagen BLACK: {e}")
                    BLack_R_Lin = None
                    BLack_G_Lin = None
                    BLack_B_Lin = None
            
            
            
                        
            else:
                print("No se pudo procesar la imagen BLACK")
                BLack_R_Lin = None
                BLack_G_Lin = None
                BLack_B_Lin = None
            with h5py.File(output_hdf5, 'w') as hdf5file:    
             
                black_group = hdf5file.create_group('Black_Level')
                if BLack_R_Lin is not None:
                    black_group.create_dataset('Red_Channel', data=BLack_R_Lin)
                    black_group.create_dataset('Green_Channel', data=BLack_G_Lin)
                    black_group.create_dataset('Blue_Channel', data=BLack_B_Lin)
                    print("Canales BLACK guardados en HDF5 en grupo 'Black_Level'")   
                
                
                
                
                
                # Crear un grupo para las imágenes
                img_group = hdf5file.create_group('Cam_Images')
                for archivo_dng in archivos_dng:
                    try:
                        with rawpy.imread(archivo_dng) as raw:

                            # 1) Leer el mosaico RAW sin procesar (solo visible)
                            mosaic = raw.raw_image_visible.astype(np.float64)
                            pattern = raw.raw_pattern  # valores de 0 a 3 según rawpy / cámara

                            H, W = mosaic.shape

                            # Creamos SIEMPRE imagen RGB (3 canales)
                            rgb_image = np.zeros((H//2, W//2, 3), dtype=np.float64)

                            print("Patrón Bayer detectado:")
                            print(pattern)
                            print("Valores únicos en el patrón:", set(pattern.flatten()))

                            # --- DEMOSAIC MANUAL SEGURO ---
                            for i in range(2):
                                for j in range(2):
                                    chan = int(pattern[i, j])

                                    # VALIDACIÓN: solo usar canales 0, 1, 2
                                    if chan in (0, 1, 2):
                                        rgb_image[:, :, chan] += mosaic[i::2, j::2]
                                    else:
                                        print(f"⚠️  Canal inválido en patrón ({chan}). Se ignora.")

                            print("Forma del rgb_image:", rgb_image.shape)
                            print("Cantidad de canales:", rgb_image.shape[2])
                            #  Flip horizontal (izquierda ⇄ derecha)
                            rgb_image = np.flip(rgb_image, axis=1)

                            #  Flip vertical (arriba ⇅ abajo)
                            rgb_image = np.flip(rgb_image, axis=0)
                            # Separación final de canales
                            Red_Chan   = rgb_image[:, :, 0]
                            Green_Chan = rgb_image[:, :, 1]
                            Blue_Chan  = rgb_image[:, :, 2]
                            
                            

                            #Linealizacion de datos de canlaes Rojo Verde y Azul
                            Bit_Deph = 65536 #profundidad de bit de la camara para normalizar 15 bits bmcc
                            
                            #AQUI HAY QUE OPERAR LA SENSIBILIDAD ESPECTRAL+++++++++++++++++++++++++++++++++
                            #Linealizacion canal ROJO 
                            Green_Channel = Green_Chan/Bit_Deph   # Valor de la variable independiente x
                            Green_Channel = np.clip(Green_Channel, 0.00386734008789062, 0.96) 
                            
                            
                            #Linealizacion de datos de canlaes Rojo Verde y Azul
                            radiancia = np.array([
                            0.958043632507324, 0.84666811520265, 0.746644333315567, 0.637196469195012, 0.519181257589482,
                            0.323631551244929, 0.185461654680995, 0.127953334688101, 0.0940266386476001, 0.0594359731770137,
                            0.0394097984308848, 0.0243741035947537, 0.0114952384879651, 0.00627558203274415, 0.00368181758166799,
                            0.0018638264453563, 0.00080554484727477, 0.000429866660058618, 0.000316777673256949, 0.000275011854267696,
                            0.000237101341646682, 0.00018717512417799, 0.000162115632784439, 0.000119942864789649,
                            0.000091841965038932, 0.000063826738763063, 0.000036882430922817, 0.000021846736086686
                            ])

                            adc_norm = np.array([
                            0.958043632507324, 0.957167739868164, 0.956091194152832, 0.947243347167968, 0.83707347869873,
                            0.542864151000976, 0.315035247802734, 0.218397064208984, 0.16173168182373, 0.104339065551757,
                            0.0694863510131836, 0.0442330169677734, 0.022803726196289, 0.0141034317016601, 0.00990962982177734,
                            0.00691165924072265, 0.00520278930664062, 0.00458816528320312, 0.00440460205078125,
                            0.00433494567871093, 0.00427070617675781, 0.00417095184326171, 0.0041391372680664,
                            0.00406291961669921, 0.00400611877441406, 0.00395317077636718, 0.0039108657836914,
                            0.00386734008789062
                            ])


                            # ============================================================
                            # 2. Ordenar los puntos por ADC → PCHIP lo requiere
                            # ============================================================
                            idx = np.argsort(adc_norm)
                            adc_sorted = adc_norm[idx]
                            rad_sorted = radiancia[idx]

                            # ============================================================
                            # 3. Construir el interpolador PCHIP
                            # ============================================================
                            pchip = PchipInterpolator(adc_sorted, rad_sorted)

                            #img_norm = 0.004
                            # ============================================================
                            # 4. Función que linealiza una imagen completa normalizada 0–1
                            # ============================================================
                            def linealizar_imagen_pchip(img_norm):
                                """
                                img_norm: imagen 2D o 3D en rango 0–1 (float32 o float64)
                                retorna: imagen linealizada (radiancia)
                                """
                                
                                return pchip(img_norm)


                            Green_Linealizadox = linealizar_imagen_pchip(Green_Channel)
                            Green_Linealizado = Green_Linealizadox #- BLack_G_Lin
                            Green_Linealizado = np.clip(Green_Linealizado, 1.02e-8, None)
#posible problema en las curvas de linealizacion mal puestas, la del sheet deben andar si o si
                            #Linealizacion Canal AZUL 
                
                            Blue_Channel = Blue_Chan/Bit_Deph    # Valor de la variable independiente x
                            Blue_Linealizadox = -7.266818e-03 * Blue_Channel**0 + 4.029331e+00 * Blue_Channel**1 + -8.735383e-01 * Blue_Channel**2 + -3.414697e+01 * Blue_Channel**3 + 4.101048e+02 * Blue_Channel**4 + -1.877658e+03 * Blue_Channel**5 + 4.629160e+03 * Blue_Channel**6 + -6.720881e+03 * Blue_Channel**7 + 5.764003e+03 * Blue_Channel**8 + -2.706965e+03 * Blue_Channel**9 + 5.374341e+02 * Blue_Channel**10
                            Blue_Linealizado = Blue_Channel- BLack_B_Lin
                            Blue_Linealizado = np.clip(Blue_Linealizado, 1.0259e-5, None)
                           # rgb_image = np.dstack((Red_Linealizado, Green_Linealizado, Blue_Linealizado))


                            # Detectar la longitud de onda desde el nombre del archivo
                            nombre_archivo = os.path.basename(archivo_dng)
                            wavelength = int(nombre_archivo[:3])  # Primeros 3 dígitos

                            # Seleccionar canal según rango
                            if 420 <= wavelength <= 480: 
                                rgb_image = Green_Linealizado
                                var_name = "Hmap_BlueLin"
                            elif 490 <= wavelength <= 550:
                                rgb_image = Green_Linealizado
                                var_name = "Hmap_GreenLin"
                            elif 560 <= wavelength <= 720:
                                rgb_image = Green_Linealizado
                                var_name = "Hmap_RedLin"
                            else:
                                print(f"Longitud de onda {wavelength} fuera de rango esperado, se omite {nombre_archivo}")
                                print("rgb_image", rgb_image.shape)


                                continue

                            

                            Gray_Image = rgb_image        
                            # Unir los valores maximos de los 3 canales en un solo canal
                            #max_channel_image = np.max(rgb_image, axis=-1)
                            nombre_archivo = os.path.basename(archivo_dng)
                            nombre_variable = f"{nombre_archivo[:3]}_SP"
                            img_group.create_dataset(nombre_variable, data=Gray_Image)
                            
                            # Abrimos el archivo viejo que contiene HMAP
                            with h5py.File("D:/01_Doctorado/ilav/01_Doctorado/Proyectos/00_TESIS/01_HyperCam/HyCam_v02/03_Homogeneizacion/01_RAW/hicamv2 181125 homogeneidad_1999-12-31_2104_C0001/Hm_256_v26.h5", "r") as hmap_file:

                                # Confirmamos que existe el grupo Hmap
                                if "HMap" not in hmap_file:
                                    raise KeyError("El archivo Hmap no contiene el grupo 'Hmap'")

                                hmap_group = hmap_file["HMap"]

                                # Comprobamos si existe la misma clave en el archivo Hmap
                                if nombre_variable in hmap_group.keys():

                                    # Tomamos el HMAP equivalente
                                    hmap_image = hmap_group[nombre_variable][()]
                                    print("Gray nan:", np.isnan(Gray_Image).any())
                                    print("Hmap nan:", np.isnan(hmap_image).any())

                                    print("Gray inf:", np.isinf(Gray_Image).any())
                                    print("Hmap inf:", np.isinf(hmap_image).any())

                                    print("Gray min/max:", np.min(Gray_Image), np.max(Gray_Image))
                                    print("Hmap min/max:", np.min(hmap_image), np.max(hmap_image))

                                    print("Shapes:", Gray_Image.shape, hmap_image.shape)
                                    # Multiplicación pixel a pixel con tu imagen recién creada
                                    producto =  hmap_image #*Gray_Image #* hmap_image ##############################################################################################################################################################
                                    print("Gray dtype:", Gray_Image.dtype)
                                    print("Hmap dtype:", hmap_image.dtype)
                                    # Crear grupo resultado si no existe
                                    if "Hmap_Result" not in hdf5file:
                                        result_group = hdf5file.create_group("Hmap_Result")
                                    else:
                                        result_group = hdf5file["Hmap_Result"]

                                    # Guardar el resultado con el mismo nombre de variable
                                    result_group.create_dataset(nombre_variable, data=producto)

                                    print(f"✔ Multiplicado {nombre_variable} con Hmap y guardado en Hmap_Result")

                                else:
                                    print(f"✘ No existe Hmap para {nombre_variable} en el archivo Hmap_Original.h5")

                            
                            
                            
                            print('Leido', nombre_archivo)
                            if rgb_image.ndim == 2:
                                print(f"{var_name} → Imagen monocanal (grises)")
                            elif rgb_image.ndim == 3:
                                print(f"{var_name} → Imagen multicanal con {rgb_image.shape[2]} canales")
                            else:
                                print(f"{var_name} → Dimensiones inesperadas: {rgb_image.shape}")

                    except Exception as e:
                        print(f"Se produjo un error al procesar la imagen {archivo_dng}: {e}")

            print(f"Datos guardados en {output_hdf5}")

    # Seleccionar archivo SpectroLuz
    #spectroluz_path = filedialog.askopenfilename(title='Seleccionar archivo SpectroLuz', filetypes=[('CSV files', '*.csv')])

    def mostrar_dialogo_exito():
        def insertar_csv(titulo, campo):
            csv_path = filedialog.askopenfilename(title=titulo, filetypes=[('Archivos CSV', '*.csv')])
            if csv_path:
                campo.insert(tk.END, f"\n# {os.path.basename(csv_path)}\n")
                with open(csv_path, newline='') as csvfile:
                    reader = csv.reader(csvfile)
                    next(reader)  # Omitir la primera fila (encabezados)
                    for row in reader:
                        if len(row) >= 2:
                            campo.insert(tk.END, f"{row[0]}: {row[1]}\n")
                campo.insert(tk.END, "\n")

        def guardar_informacion():
            camera_name = entrada_camera.get()
            shutter_speed = entrada_shutter.get()
            aperture = entrada_aperture.get()
            sensitivity = entrada_sensitivity.get()
            white_balance = entrada_white_balance.get()
            spectral_sensitivity_camera = campo_spectral_sensitivity_camera.get("1.0", tk.END)
            spectral_emision_Iluminant = Spectral_Iluminante.get("1.0", tk.END)
            ###LightSpectrum = spectroluz_path.get("1.0", tk.END)
            with h5py.File(output_hdf5, 'a') as hdf5file:
                hdf5file.attrs['camera_name'] = camera_name
                hdf5file.attrs['shutter_speed'] = shutter_speed
                hdf5file.attrs['aperture'] = aperture
                hdf5file.attrs['sensitivity'] = sensitivity
                hdf5file.attrs['white_balance'] = white_balance
                hdf5file.attrs['spectral_sensitivity_camera'] = spectral_sensitivity_camera

            with h5py.File(output_hdf5, 'a') as hdf5file:
                # Crear un grupo para la sensibilidad espectral
                spectral_group = hdf5file.create_group('Cam_spectral_sensitivity')
                lines = spectral_sensitivity_camera.strip().split('\n')
                for line in lines:
                    if line.startswith('#') or not line.strip():
                        continue
                    parts = line.split(':')
                    if len(parts) == 2:
                        key, value = parts
                        spectral_group.create_dataset(key.strip(), data=float(value.strip()))

            with h5py.File(output_hdf5, 'a') as hdf5file:
                # Crear un grupo para la sensibilidad espectral
                ILUMinante_group = hdf5file.create_group('Iluminante')
                lines = spectral_emision_Iluminant.strip().split('\n')
                for line in lines:
                    if line.startswith('#') or not line.strip():
                        continue
                    parts = line.split(':')
                    if len(parts) == 2:
                        key, value = parts
                        ILUMinante_group.create_dataset(key.strip(), data=float(value.strip()))


            messagebox.showinfo("Finished", "All images were saved successfully.")
            dialog.destroy()

        dialog = tk.Tk()
        dialog.title("Additional Information")
        tk.Label(dialog, text="Orientation:").pack()
        entrada_sensitivity = tk.Entry(dialog)
        entrada_sensitivity.pack()

        tk.Label(dialog, text="Time:").pack()
        entrada_sensitivity = tk.Entry(dialog)
        entrada_sensitivity.pack()

        tk.Label(dialog, text="ID:").pack()
        entrada_sensitivity = tk.Entry(dialog)
        entrada_sensitivity.pack()
        
        tk.Label(dialog, text="GPS Location:").pack()
        entrada_sensitivity = tk.Entry(dialog)
        entrada_sensitivity.pack()
        
        tk.Label(dialog, text="Camera Name:").pack()
        entrada_camera = tk.Entry(dialog)
        entrada_camera.pack()

        tk.Label(dialog, text="Shutter Speed:").pack()
        entrada_shutter = tk.Entry(dialog)
        entrada_shutter.pack()

        tk.Label(dialog, text="Aperture:").pack()
        entrada_aperture = tk.Entry(dialog)
        entrada_aperture.pack()

        tk.Label(dialog, text="Sensitivity:").pack()
        entrada_sensitivity = tk.Entry(dialog)
        entrada_sensitivity.pack()


        tk.Label(dialog, text="White Balance:").pack()
        entrada_white_balance = tk.Entry(dialog)
        entrada_white_balance.pack()

        tk.Label(dialog, text="Camera Spectral Sensitivity:").pack()
        campo_spectral_sensitivity_camera = tk.Text(dialog, height=10)
        campo_spectral_sensitivity_camera.pack()

        tk.Label(dialog, text="Illuminant Spectral Emission:").pack()
        Spectral_Iluminante = tk.Text(dialog, height=10)
        Spectral_Iluminante.pack()

        boton_insertar_camera = tk.Button(dialog, text="Insert Spectral Sensitivity", command=lambda: insertar_csv("Select Camera Spectral Sensitivity CSV", campo_spectral_sensitivity_camera))
        boton_insertar_camera.pack()

        boton_insertar_Luz = tk.Button(dialog, text="Insert Light Source Spectrum", command=lambda: insertar_csv("Select Light Source Spectrum CSV", Spectral_Iluminante))
        boton_insertar_Luz.pack()

        tk.Button(dialog, text="Save", command=guardar_informacion).pack()

        dialog.mainloop()


    root = tk.Tk()
    root.withdraw()
    archivos_dng = Separar31DNGporPulso()
    if archivos_dng:
        #Separar31DNGporPulso()
        procesar_y_guardar_hdf5(archivos_dng)
        
        mostrar_dialogo_exito()
import h5py
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import Rectangle
import pandas as pd
from tkinter import Tk, Frame, Button, Label, Scale, filedialog, messagebox, Canvas, simpledialog
from tkinter import *
import matplotlib.gridspec as gridspec # Import gridspec for more control


# Global variables
modo_medicion = "Radiancia"  # Can be "Radiancia" or "Reflectancia"
ptfe_reference = None
maximo_global = None # Cambia la escala de la grafica espectral
SpectrlRad = None
imagen_rgb = None
ax_img = None
rect = None
x, y = 0, 0
tamaño_actual = 0
fig = None
canvas = None
ptfe_indicator = None
ax_curve = None
ax_vectorscope = None


def abrir_hypercube():
    Hypercubo = filedialog.askopenfilename(title='Seleccionar Hypercube', filetypes=[('h5 files', '*.h5')])
    if not Hypercubo:
        return

    def procesar_archivo(Hypercubo):
        global modo_medicion, ptfe_reference, maximo_global, SpectrlRad, ax_curve, ax_vectorscope

        modo_medicion = "Radiancia"  # Reset to Radiancia on new file
        ptfe_reference = None # Reset PTFE reference on new file
        
        try:
            with h5py.File(Hypercubo, 'r') as archivo:
                HMAP = {key: archivo["Hmap_Result"][key][:] for key in archivo["Hmap_Result"]}
                dic_cam_images = {key: archivo["Cam_Images"][key][:] for key in archivo["Cam_Images"]}
                                
                CoefDeCorrec = {
                    "420_SP": 2.964376061,
                    "430_SP": 6.687692977,
                    "440_SP": 11.35139961,
                    "450_SP": 12.53727712,
                    "460_SP": 7.384315771,
                    "470_SP": 3.64668524,
                    "480_SP": 1.90371348,
                    "490_SP": 1.430150191,
                    "500_SP": 1.139105149,
                    "510_SP": 0.9432167156,
                    "520_SP": 0.7831570432,
                    "530_SP": 0.678801939,
                    "540_SP": 0.6096392415,
                    "550_SP": 0.6046473037,
                    "560_SP": 0.6232622329,
                    "570_SP": 0.6642518026,
                    "580_SP": 0.7554300937,
                    "590_SP": 0.8922940967,
                    "600_SP": 1.127102724,
                    "610_SP": 1.381736654,
                    "620_SP": 1.621656221,
                    "630_SP": 1.891540087,
                    "640_SP": 2.011836026,
                    "650_SP": 1.896409092,
                    "660_SP": 1.674143676,
                    "670_SP": 1.425948997,
                    "680_SP": 1.14423789,
                    "690_SP": 0.931872705,
                    "700_SP": 0.7811568763,
                    "710_SP": 0.6840868838,
                    "720_SP": 0.6348971498
                }# valores para luz led en cabina
                #coeficiente de correccion con jaz
                 #                   '420_SP': 5343.420499,
                  #  '430_SP': 3993.141095,
                   # '440_SP': 4113.321469,
                #    '450_SP': 3905.969222,
                 #   '460_SP': 2924.306064,
                  #  '470_SP': 2123.765381,
                   # '480_SP': 1524.939325,
                   # '490_SP': 964.2152484,
                #    '500_SP': 629.7266414,
                 #   '510_SP': 455.6014189,
                  #  '520_SP': 331.578448,
                #    '530_SP': 288.0973594,
                 #   '540_SP': 254.5144694,
                 #   '550_SP': 249.9064851,
                 #   '560_SP': 261.652352,
                 #   '570_SP': 270.7388702,
                 #   '580_SP': 306.8500725,
                 #   '590_SP': 348.4399809,
                 #   '600_SP': 437.3674007,
                 #   '610_SP': 498.5319941,
                 #   '620_SP': 532.4967361,
                 #   '630_SP': 533.732002,
                 #   '640_SP': 521.9334058,
                 #   '650_SP': 448.6821527,
                  #  '660_SP': 376.2954475,
                  #  '670_SP': 343.9193964,
                  #  '680_SP': 311.9923096,
                 #   '690_SP': 238.7354609,
                  #  '700_SP': 237.0060093,
                 #   '710_SP': 258.0836888,
                #    '720_SP': 199.4477414
                #}
                

                # Sets de claves
                keys_cam   = set(dic_cam_images.keys())
                keys_hmap  = set(HMAP.keys())
                keys_coef  = set(CoefDeCorrec.keys())

                # Intersección (las que sí existen en todos)
                common_keys = keys_cam & keys_hmap & keys_coef

                # Detectar faltantes
                faltan_en_cam   = (keys_hmap | keys_coef) - keys_cam
                faltan_en_hmap  = (keys_cam | keys_coef) - keys_hmap
                faltan_en_coef  = (keys_cam | keys_hmap) - keys_coef

                if faltan_en_cam:
                    print("⚠️ Faltan claves en dic_cam_images:", sorted(faltan_en_cam))

                if faltan_en_hmap:
                    print("⚠️ Faltan claves en HMAP:", sorted(faltan_en_hmap))

                if faltan_en_coef:
                    print("⚠️ Faltan claves en CoefDeCorrec:", sorted(faltan_en_coef))

                # Ordenar claves comunes por longitud de onda
                common_keys = sorted(
                    common_keys,
                    key=lambda k: int(k.split("_")[0])
                )
                
                SpectrlRad = {}

                for key in common_keys:
                    SpectrlRad[key] = (
                        dic_cam_images[key].astype(np.float32) *
                        HMAP[key].astype(np.float32) *
                        CoefDeCorrec[key]
                    )
                
                
                maximo_global = np.mean([np.max(img) for img in SpectrlRad.values()]) / 1
                
                print("dic_cam_images keys:", sorted(dic_cam_images.keys()))
                print("HMAP keys:", sorted(HMAP.keys()))
                print("CoefDeCorrec keys:", sorted(CoefDeCorrec.keys()))
                print("SpectrlRad keys:", sorted(SpectrlRad.keys()))
                
                mostrar_imagen(SpectrlRad, maximo_global)

        except Exception as e:
            messagebox.showerror("Error de archivo", f"Error al abrir o procesar el archivo: {e}")

    def calcular_estadisticas(diccionario, x, y, tamaño):
        resultados = {}
        for key, imagen in diccionario.items():
            y_end = min(y + tamaño, imagen.shape[0])
            x_end = min(x + tamaño, imagen.shape[1])
            area = imagen[y:y_end, x:x_end]

            if area.size > 0:
                promedio = np.mean(area)
                std_dev = np.std(area)
                valor_max = np.max(area)
                valor_min = np.min(area)
                mediana = np.median(area)
                resultados[key] = {
                    'Promedio': promedio, 
                    'Desviacion Std': std_dev, 
                    'Maximo': valor_max, 
                    'Minimo': valor_min,
                    'Mediana': mediana
                }
            else:
                resultados[key] = {
                    'Promedio': 0, 
                    'Desviacion Std': 0, 
                    'Maximo': 0, 
                    'Minimo': 0, 
                    'Mediana': 0
                }
        return resultados

    def mostrar_imagen(diccionario, maximo_global):
        global imagen_rgb, ax_img, rect, x, y, tamaño_actual, fig, canvas, modo_medicion, ptfe_reference, SpectrlRad, ptfe_indicator, ax_curve, ax_vectorscope
        
        # Setup the figure and grid for plots
        fig = plt.figure(figsize=(18, 10))
        fig.patch.set_facecolor('black')
        
        # Define GridSpec for more flexible layout
        gs = gridspec.GridSpec(3, 2, width_ratios=[0.65, 0.35], height_ratios=[0.6, 0.35, 0.05]) 
        
        ax_img = fig.add_subplot(gs[0, 0])
        ax_curve = fig.add_subplot(gs[1, 0])
        ax_vectorscope = fig.add_subplot(gs[:, 1])

        # Image processing
        imagen_rojo = diccionario.get('650_SP', np.zeros((512, 512)))
        imagen_verde = diccionario.get('520_SP', np.zeros((512, 512)))
        imagen_azul = diccionario.get('500_SP', np.zeros((512, 512)))
        
        imagen_rojoN = np.clip(imagen_rojo / np.max(imagen_rojo), 0, 1)
        imagen_verdeN = np.clip(imagen_verde / np.max(imagen_verde), 0, 1)
        imagen_azulN = np.clip(imagen_azul / np.max(imagen_azul), 0, 1)
        
        imagen_rgbN = np.stack([imagen_rojoN, imagen_verdeN, imagen_azulN], axis=-1)
        imagen_rgb = np.stack([imagen_rojo, imagen_verde, imagen_azul], axis=-1)
        
        img_display = ax_img.imshow(imagen_rgbN)
        ax_img.set_title("Haz clic para seleccionar el área (PTFE: zona blanca)", color='white')
        ax_img.axis('off')
        ax_img.set_facecolor('black')
        
        # Tkinter Root Window Setup
        root = Tk()
        nombre_archivo = os.path.basename(Hypercubo)
        root.title(f"Opened Hypercube - {nombre_archivo}")
        root.configure(bg='black')
        
        # Create a frame for controls at the top, spanning horizontally
        frame_controles = Frame(root, bg='black')
        frame_controles.pack(side='top', fill='x', padx=10, pady=5) 

        # Sub-frame for sliders, packed left within frame_controles
        frame_sliders = Frame(frame_controles, bg='black')
        frame_sliders.pack(side='left', padx=(0, 10))

        Label(frame_sliders, text='Ganancia', fg='white', bg='black').pack(side='left', padx=5)
        gain_slider = Scale(frame_sliders, from_=-1, to=205, resolution=0.1, orient='horizontal', bg='black', fg='white', length=300)
        gain_slider.set(1.0)
        gain_slider.pack(side='left', padx=5)
        
        Label(frame_sliders, text='Tamaño área', fg='white', bg='black').pack(side='left', padx=5)
        tamaño_slider = Scale(frame_sliders, from_=10, to=200, resolution=10, orient='horizontal', bg='black', fg='white', length=150)
        tamaño_slider.set(100)
        tamaño_slider.pack(side='left', padx=5)
        
        # Frame for buttons, packed left within frame_controles, next to sliders
        frame_buttons_group1 = Frame(frame_controles, bg='black')
        frame_buttons_group1.pack(side='left', padx=(10, 0))

        def cambiar_modo_medicion():
            global modo_medicion
            if modo_medicion == "Radiancia":
                modo_medicion = "Reflectancia"
            else:
                modo_medicion = "Radiancia"
            btn_medicion.config(text=f"Medir {modo_medicion}")
            if hasattr(mostrar_imagen, 'ultimos_resultados'):
                actualizar_grafico(mostrar_imagen.ultimos_resultados)

        btn_medicion = Button(frame_buttons_group1, text=f"Medir {modo_medicion}", command=cambiar_modo_medicion, 
                                 bg='black', fg='white', width=15)
        btn_medicion.pack(side='left', padx=5)

        # Spacer frame
        frame_spacing1 = Frame(frame_controles, width=20, bg='black')
        frame_spacing1.pack(side='left')

        # Frame for PTFE controls
        frame_ptfe_group = Frame(frame_controles, bg='black')
        frame_ptfe_group.pack(side='left', padx=(0, 10))
        
        def capturar_ptfe():
            global ptfe_reference, ptfe_indicator
            if hasattr(mostrar_imagen, 'ultimos_resultados'):
                ptfe_reference = mostrar_imagen.ultimos_resultados
                ptfe_indicator.config(bg='green')
                ptfe_indicator.coords(ptfe_indicator.find_all()[0], 2, 2, 18, 18)
                messagebox.showinfo("PTFE", "Referencia PTFE capturada correctamente")
            else:
                messagebox.showerror("Error", "Primero seleccione un área de PTFE haciendo click en la zona blanca")
        
        btn_ptfe = Button(frame_ptfe_group, text="Capturar PTFE", command=capturar_ptfe, 
                                 bg='black', fg='white', width=15)
        btn_ptfe.pack(side='left', padx=5)
        
        ptfe_indicator = Canvas(frame_ptfe_group, width=20, height=20, bg='black', bd=0, highlightthickness=0)
        ptfe_indicator.pack(side='left')
        ptfe_indicator.create_oval(2, 2, 18, 18, fill='red', outline='white')
        
        def ingresar_radiancia_ptfe_manual():
            global ptfe_reference, ptfe_indicator
            ptfe_data = {}
            bands = sorted(SpectrlRad.keys())

            dialog_window = Toplevel(root)
            dialog_window.title("Ingresar Radiancia PTFE Manual")
            dialog_window.configure(bg='black')

            entries = {}
            for i, band in enumerate(bands):
                frame_row = Frame(dialog_window, bg='black')
                frame_row.pack(pady=2, padx=5, fill='x')
                Label(frame_row, text=f"{band}:", fg='white', bg='black').pack(side='left')
                entry = Entry(frame_row, width=15, bg='gray20', fg='white', insertbackground='white')
                entry.pack(side='right')
                entries[band] = entry

            def guardar_manual():
                try:
                    for band, entry in entries.items():
                        val = float(entry.get())
                        ptfe_data[band] = {'Promedio': val, 'Desviacion Std': 0, 'Maximo': val, 'Minimo': val, 'Mediana': val}
                    ptfe_reference = ptfe_data
                    ptfe_indicator.config(bg='green')
                    ptfe_indicator.coords(ptfe_indicator.find_all()[0], 2, 2, 18, 18)
                    messagebox.showinfo("Guardado", "Radiancia PTFE manual guardada correctamente.")
                    dialog_window.destroy()
                except ValueError:
                    messagebox.showerror("Error", "Por favor, ingrese valores numéricos válidos para todas las bandas.")
            
            def cargar_radiancia_ptfe_csv():
                global ptfe_reference, ptfe_indicator
                filepath = filedialog.askopenfilename(
                    title="Cargar Radiancia PTFE desde CSV",
                    filetypes=[("CSV files", "*.csv")]
                )
                if filepath:
                    try:
                        df_ptfe = pd.read_csv(filepath)
                        required_cols = ['Banda', 'Promedio', 'Desviacion Std', 'Minimo', 'Maximo', 'Mediana']
                        if not all(col in df_ptfe.columns for col in required_cols):
                            required_cols_old = ['Banda', 'Promedio', 'Desviacion Std', 'Minimo', 'Maximo']
                            if not all(col in df_ptfe.columns for col in required_cols_old):
                                messagebox.showerror("Error", "El archivo CSV no tiene el formato esperado (columnas: Banda, Promedio, Desviacion Std, Minimo, Maximo, Mediana).")
                                return
                            else:
                                df_ptfe['Mediana'] = df_ptfe['Promedio']

                        loaded_ptfe_data = {}
                        for index, row in df_ptfe.iterrows():
                            loaded_ptfe_data[row['Banda']] = {
                                'Promedio': row['Promedio'],
                                'Desviacion Std': row['Desviacion Std'],
                                'Maximo': row['Maximo'],
                                'Minimo': row['Minimo'],
                                'Mediana': row['Mediana']
                            }
                        ptfe_reference = loaded_ptfe_data
                        ptfe_indicator.config(bg='green')
                        ptfe_indicator.coords(ptfe_indicator.find_all()[0], 2, 2, 18, 18)
                        messagebox.showinfo("Cargado", f"Radiancia PTFE cargada desde {filepath}")
                        dialog_window.destroy()
                    except Exception as e:
                        messagebox.showerror("Error", f"Error al cargar el archivo CSV: {e}")

            def guardar_radiancia_ptfe_csv():
                if ptfe_reference:
                    filepath = filedialog.asksaveasfilename(
                         defaultextension=".csv",
                        filetypes=[("CSV files", "*.csv")],
                        title="Guardar Radiancia PTFE como..."
                    )
                    if filepath:
                        data_to_save = []
                        for band, stats in ptfe_reference.items():
                            data_to_save.append([band, stats['Promedio'], stats['Desviacion Std'], stats['Minimo'], stats['Maximo'], stats['Mediana']])
                        df_ptfe_save = pd.DataFrame(data_to_save, columns=['Banda', 'Promedio', 'Desviacion Std', 'Minimo', 'Maximo', 'Mediana'])
                        df_ptfe_save.to_csv(filepath, index=False)
                        messagebox.showinfo("Guardado", f"Radiancia PTFE guardada en {filepath}")
                else:
                    messagebox.showerror("Error", "No hay datos de PTFE para guardar.")

            Button(dialog_window, text="Guardar Radiancia Manual", command=guardar_manual, bg='black', fg='white').pack(pady=5)
            Button(dialog_window, text="Cargar Radiancia PTFE desde CSV", command=cargar_radiancia_ptfe_csv, bg='black', fg='white').pack(pady=5)
            Button(dialog_window, text="Guardar Radiancia PTFE a CSV", command=guardar_radiancia_ptfe_csv, bg='black', fg='white').pack(pady=5)

        btn_manual_ptfe = Button(frame_ptfe_group, text="Manual PTFE", command=ingresar_radiancia_ptfe_manual,
                                 bg='black', fg='white', width=15)
        btn_manual_ptfe.pack(side='left', padx=5)

        # Spacer frame
        frame_spacing2 = Frame(frame_controles, width=20, bg='black')
        frame_spacing2.pack(side='left')

        # Frame for saving options
        frame_guardado_group = Frame(frame_controles, bg='black')
        frame_guardado_group.pack(side='left', padx=(0, 10))
        
        def guardar_csv():
            if hasattr(mostrar_imagen, 'ultimos_resultados'):
                archivo_csv = filedialog.asksaveasfilename(
                     defaultextension=".csv", 
                    filetypes=[("CSV files", "*.csv")],
                    title="Guardar radiancia como..."
                )
                if archivo_csv:
                    resultados = mostrar_imagen.ultimos_resultados
                    filas = []
                    for key, valores in resultados.items():
                        filas.append([key, valores['Promedio'], valores['Desviacion Std'], valores['Minimo'], valores['Maximo'], valores['Mediana']])
                    
                    df_totales = pd.DataFrame(filas, columns=['Banda', 'Promedio', 'Desviacion Std', 'Minimo', 'Maximo', 'Mediana'])
                    df_totales.to_csv(archivo_csv, index=False)
                    messagebox.showinfo("Guardado", f"Radiancia guardada en {archivo_csv}")
        
        def guardar_reflectancia():
            if modo_medicion == "Reflectancia" and hasattr(mostrar_imagen, 'ultimos_resultados') and ptfe_reference:
                archivo_csv = filedialog.asksaveasfilename(
                     defaultextension=".csv", 
                    filetypes=[("CSV files", "*.csv")],
                    title="Guardar reflectancia como..."
                )
                if archivo_csv:
                    df_muestra = pd.DataFrame(mostrar_imagen.ultimos_resultados).T
                    df_ptfe = pd.DataFrame(ptfe_reference).T
                    
                    datos_reflectancia = []
                    for key in df_muestra.index:
                        if key in df_ptfe.index and df_ptfe.loc[key, 'Promedio'] != 0:
                            reflectancia = df_muestra.loc[key, 'Promedio'] / df_ptfe.loc[key, 'Promedio']
                            reflectancia_std = reflectancia * np.sqrt(
                                (df_muestra.loc[key, 'Desviacion Std']/df_muestra.loc[key, 'Promedio'])**2 + 
                                (df_ptfe.loc[key, 'Desviacion Std']/df_ptfe.loc[key, 'Promedio'])**2)
                            reflectancia_min = df_muestra.loc[key, 'Minimo'] / df_ptfe.loc[key, 'Maximo']
                            reflectancia_max = df_muestra.loc[key, 'Maximo'] / df_ptfe.loc[key, 'Minimo']
                            reflectancia_mediana = df_muestra.loc[key, 'Mediana'] / df_ptfe.loc[key, 'Mediana']
                            datos_reflectancia.append([key, reflectancia, reflectancia_std, reflectancia_min, reflectancia_max, reflectancia_mediana])
                    
                    df_reflectancia = pd.DataFrame(datos_reflectancia, columns=['Banda', 'Promedio', 'Desviacion Std', 'Minimo', 'Maximo', 'Mediana'])
                    df_reflectancia.to_csv(archivo_csv, index=False)
                    messagebox.showinfo("Guardado", f"Reflectancia guardada en {archivo_csv}")
            else:
                messagebox.showerror("Error", "Debe estar en modo Reflectancia y tener PTFE capturado")
        
        def guardar_grafica():
            archivo_img = filedialog.asksaveasfilename(
                 defaultextension=".png", 
                filetypes=[("PNG files", "*.png"), ("JPEG files", "*.jpg")],
                title="Guardar gráfica como..."
            )
            if archivo_img:
                fig.savefig(archivo_img, dpi=300, bbox_inches='tight')
                messagebox.showinfo("Guardado", f"Gráfica guardada en {archivo_img}")
        
        # Nueva función para guardar el cubo hiperespectral en formato MATLAB
        def guardar_hypercube_matlab():
            try:
                # Crear matriz 3D ordenando las bandas espectrales
                bandas_ordenadas = sorted(SpectrlRad.keys())
                
                # Obtener dimensiones de la primera imagen (asumimos que todas tienen las mismas dimensiones)
                height, width = next(iter(SpectrlRad.values())).shape
                
                # Crear matriz 3D (height x width x num_bandas)
                hypercube_3d = np.zeros((height, width, len(bandas_ordenadas)))
                
                # Llenar la matriz con los datos de cada banda
                for i, banda in enumerate(bandas_ordenadas):
                    hypercube_3d[:, :, i] = SpectrlRad[banda]
                
                # Pedir al usuario donde guardar el archivo
                archivo_mat = filedialog.asksaveasfilename(
                    defaultextension=".mat",
                    filetypes=[("MATLAB files", "*.mat")],
                    title="Guardar cubo hiperespectral como..."
                )
                
                if archivo_mat:
                    # Guardar en formato MATLAB
                    from scipy.io import savemat
                    savemat(archivo_mat, {'hypercube': hypercube_3d, 'bandas': bandas_ordenadas})
                    messagebox.showinfo("Guardado", f"Cubo hiperespectral guardado en {archivo_mat}")
            
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo guardar el cubo hiperespectral: {str(e)}")

        Button(frame_guardado_group, text='Guardar Radiancia', command=guardar_csv, 
                 bg='black', fg='white', width=15).pack(side='left', padx=5)
        Button(frame_guardado_group, text='Guardar Reflectancia', command=guardar_reflectancia, 
                 bg='black', fg='white', width=15).pack(side='left', padx=5)
        Button(frame_guardado_group, text='Guardar Gráfica', command=guardar_grafica, 
                 bg='black', fg='white', width=15).pack(side='left', padx=5)
        # Nuevo botón para guardar el cubo hiperespectral
        Button(frame_guardado_group, text='Guardar Hypercube (.mat)', command=guardar_hypercube_matlab, 
                 bg='black', fg='white', width=20).pack(side='left', padx=5)
        
        def actualizar_grafico(resultados):
            ax_curve.cla()
            ax_curve.set_facecolor('black')
            ax_curve.tick_params(axis='x', colors='white', rotation=45)
            ax_curve.tick_params(axis='y', colors='white')
            ax_curve.grid(color='gray', linestyle=':', alpha=0.3)

            if modo_medicion == "Radiancia":
                df = pd.DataFrame(resultados).T
                ax_curve.plot(df.index, df['Promedio'], label='Radiancia Promedio', marker='o', color='blue')
                ax_curve.fill_between(df.index, 
                                        df['Promedio'] - df['Desviacion Std'], 
                                        df['Promedio'] + df['Desviacion Std'], 
                                        color='blue', alpha=0.2, label='±1 Desviación Std')
                ax_curve.fill_between(df.index, 
                                        df['Minimo'], 
                                        df['Maximo'], 
                                        color='gray', alpha=0.1, label='Rango Min-Max')
                ax_curve.set_ylabel('Radiancia', color='white')
                ax_curve.set_ylim(0, df['Maximo'].max() * 1.1)
                ax_curve.set_title(f'Curva de Radiancia', color='white', pad=20)
                ax_curve.set_xlabel('Banda Espectral (nm)', color='white')
                ax_curve.set_xticks(np.arange(len(df.index)), labels=df.index)

            elif modo_medicion == "Reflectancia":
                if ptfe_reference:
                    df = pd.DataFrame(resultados).T
                    df_ptfe = pd.DataFrame(ptfe_reference).T
                    reflectancia = {}
                    reflectancia_std = {}
                    reflectancia_min = {}
                    reflectancia_max = {}
                    reflectancia_mediana = {}
                    
                    for key in df.index:
                        if key in df_ptfe.index and df_ptfe.loc[key, 'Promedio'] != 0:
                            reflectancia[key] = df.loc[key, 'Promedio'] / df_ptfe.loc[key, 'Promedio']
                            reflectancia_std[key] = reflectancia[key] * np.sqrt(
                                (df.loc[key, 'Desviacion Std']/df.loc[key, 'Promedio'])**2 + 
                                (df_ptfe.loc[key, 'Desviacion Std']/df_ptfe.loc[key, 'Promedio'])**2)
                            reflectancia_min[key] = df.loc[key, 'Minimo'] / df_ptfe.loc[key, 'Maximo']
                            reflectancia_max[key] = df.loc[key, 'Maximo'] / df_ptfe.loc[key, 'Minimo']
                            reflectancia_mediana[key] = df.loc[key, 'Mediana'] / df_ptfe.loc[key, 'Mediana']

                    if reflectancia:
                        ax_curve.plot(reflectancia.keys(), reflectancia.values(), 
                                             label='Reflectancia Promedio', marker='o', color='green')
                        ax_curve.fill_between(reflectancia.keys(), 
                                             [r - s for r, s in zip(reflectancia.values(), reflectancia_std.values())], 
                                             [r + s for r, s in zip(reflectancia.values(), reflectancia_std.values())], 
                                             color='green', alpha=0.2, label='±1 Desviación Std')
                        ax_curve.fill_between(reflectancia.keys(), 
                                             reflectancia_min.values(), 
                                             reflectancia_max.values(), 
                                             color='gray', alpha=0.1, label='Rango Min-Max')
                        
                        ax_curve.plot(reflectancia_mediana.keys(), reflectancia_mediana.values(), 
                                             label='Reflectancia Mediana', linestyle='--', color='purple')

                        ax_curve.set_ylabel('Reflectancia', color='white')
                        ax_curve.set_ylim(0, 1.2)
                        ax_curve.set_title(f'Curva de Reflectancia', color='white', pad=20)
                        ax_curve.set_xlabel('Banda Espectral (nm)', color='white')
                        ax_curve.set_xticks(np.arange(len(df.index)), labels=df.index)

                    else:
                        ax_curve.text(0.5, 0.5, '1. Seleccione área PTFE\n2. Click en "Capturar PTFE"\no ingrese manualmente', 
                                             ha='center', va='center', color='white', fontsize=12, transform=ax_curve.transAxes)
                        ax_curve.set_xlabel('', color='white')
                        ax_curve.set_xticks([])
                else:
                    ax_curve.text(0.5, 0.5, '1. Seleccione área PTFE\n2. Click en "Capturar PTFE"\no ingrese manualmente', 
                                         ha='center', va='center', color='white', fontsize=12, transform=ax_curve.transAxes)
                    ax_curve.set_xlabel('', color='white')
                    ax_curve.set_xticks([])

            ax_curve.legend(facecolor='black', edgecolor='white', labelcolor='white')
            
            ax_vectorscope.cla()
            ax_vectorscope.set_facecolor('black')
            ax_vectorscope.set_aspect('equal', adjustable='box')
            ax_vectorscope.set_xticks([])
            ax_vectorscope.set_yticks([])
            ax_vectorscope.spines['top'].set_visible(False)
            ax_vectorscope.spines['right'].set_visible(False)
            ax_vectorscope.spines['bottom'].set_visible(False)
            ax_vectorscope.spines['left'].set_visible(False)

            current_x, current_y = rect.get_xy()
            current_tamaño = int(rect.get_width())

            if modo_medicion == "Radiancia":
                data_to_plot_for_vectorscope = {}
                for band_key, img_array in SpectrlRad.items():
                    data_to_plot_for_vectorscope[band_key] = img_array[int(current_y):int(current_y)+current_tamaño, int(current_x):int(current_x)+current_tamaño]
                title_suffix_vectorscope = "Radiancia"
                
            elif modo_medicion == "Reflectancia":
                if ptfe_reference:
                    data_to_plot_for_vectorscope = {}
                    for band_key, img_array in SpectrlRad.items():
                        if band_key in ptfe_reference and ptfe_reference[band_key]['Promedio'] != 0:
                            pixel_radiance_area = img_array[int(current_y):int(current_y)+current_tamaño, int(current_x):int(current_x)+current_tamaño]
                            data_to_plot_for_vectorscope[band_key] = pixel_radiance_area / ptfe_reference[band_key]['Promedio']
                        else:
                            data_to_plot_for_vectorscope[band_key] = np.zeros_like(img_array[int(current_y):int(current_y)+current_tamaño, int(current_x):int(current_x)+current_tamaño])
                    title_suffix_vectorscope = "Reflectancia"
                else:
                    ax_vectorscope.text(0.5, 0.5, '1. Seleccione área PTFE\n2. Click en "Capturar PTFE"\no ingrese manualmente', 
                                         ha='center', va='center', color='white', fontsize=12, transform=ax_vectorscope.transAxes)
                    fig.canvas.draw_idle()
                    fig.tight_layout()
                    fig.canvas.draw()
                    return
            
            mostrar_vectorscopio_espectral(data_to_plot_for_vectorscope, current_x, current_y, current_tamaño, title_suffix_vectorscope)

            fig.tight_layout()
            fig.canvas.draw()
        
        def mostrar_vectorscopio_espectral(diccionario_imagenes_para_vectorscopio, x_area, y_area, tamaño_area, title_suffix=""):
            ax_vectorscope.set_facecolor('black')
            ax_vectorscope.set_title(f"Vectorscopio Espectral ({title_suffix})", color='white', pad=20)
            
            ax_vectorscope.set_aspect('equal', adjustable='box')

            max_intensity = 0
            for key in diccionario_imagenes_para_vectorscopio:
                img_band_data = diccionario_imagenes_para_vectorscopio[key]
                if img_band_data.size > 0:
                    max_intensity = max(max_intensity, np.max(img_band_data))

            if max_intensity == 0:
                ax_vectorscope.text(0.5, 0.5, 'No hay datos en el área seleccionada',
                                     ha='center', va='center', color='white', fontsize=10, transform=ax_vectorscope.transAxes)
                fig.canvas.draw_idle()
                return

            if title_suffix == "Reflectancia":
                max_plot_radius = 1.2
            else:
                max_plot_radius = max_intensity * 1.1

            ax_vectorscope.set_xlim(-max_plot_radius, max_plot_radius)
            ax_vectorscope.set_ylim(-max_plot_radius, max_plot_radius)

            circle = plt.Circle((0, 0), max_plot_radius, color='gray', fill=False, linestyle='--', alpha=0.5)
            ax_vectorscope.add_patch(circle)
            
            bands = sorted(diccionario_imagenes_para_vectorscopio.keys())
            num_bands = len(bands)
            colors = plt.cm.turbo(np.linspace(0, 1, num_bands))

            for i, band in enumerate(bands):
                img_band_area = diccionario_imagenes_para_vectorscopio[band]
                
                if img_band_area.size > 0:
                    intensities = img_band_area.flatten()
                    
                    angle_rad = 2 * np.pi * (i / num_bands)
                    
                    jitter_angle = np.random.normal(0, 0.05, len(intensities))
                    
                    x_points = (intensities * np.cos(angle_rad + jitter_angle))
                    y_points = (intensities * np.sin(angle_rad + jitter_angle))

                    ax_vectorscope.scatter(x_points, y_points, color=colors[i], alpha=0.04, s=0.05) 
                    
                    label_x = max_plot_radius * np.cos(angle_rad)
                    label_y = max_plot_radius * np.sin(angle_rad)
                    ax_vectorscope.text(label_x, label_y, band.replace('_SP', ''), color='white', 
                                         ha='center', va='center', fontsize=8)

            ax_vectorscope.set_xticks([])
            ax_vectorscope.set_yticks([])
            ax_vectorscope.spines['top'].set_visible(False)
            ax_vectorscope.spines['right'].set_visible(False)
            ax_vectorscope.spines['bottom'].set_visible(False)
            ax_vectorscope.spines['left'].set_visible(False)
            
            fig.canvas.draw_idle()

        def onclick(event):
            if event.inaxes == ax_img:
                global x, y
                x, y = int(event.xdata), int(event.ydata)
                tamaño = int(tamaño_slider.get())
                
                img_height, img_width = imagen_rgb.shape[0], imagen_rgb.shape[1]
                x = max(0, min(x, img_width - tamaño))
                y = max(0, min(y, img_height - tamaño))

                rect.set_bounds(x, y, tamaño, tamaño)
                resultados = calcular_estadisticas(SpectrlRad, x, y, tamaño)
                mostrar_imagen.ultimos_resultados = resultados
                actualizar_grafico(resultados)
        
        def actualizar(val):
            gain = gain_slider.get()
            tamaño = int(tamaño_slider.get())
            
            current_x, current_y = rect.get_xy()
            x = int(current_x)
            y = int(current_y)
            
            img_height, img_width = imagen_rgb.shape[0], imagen_rgb.shape[1]
            x = max(0, min(x, img_width - tamaño))
            y = max(0, min(y, img_height - tamaño))
            
            imagen_gamma = np.clip(imagen_rgbN * gain, 0, 1)
            img_display.set_data(imagen_gamma)
            rect.set_bounds(x, y, tamaño, tamaño)
            
            if hasattr(mostrar_imagen, 'ultimos_resultados'):
                resultados = calcular_estadisticas(SpectrlRad, x, y, tamaño)
                mostrar_imagen.ultimos_resultados = resultados
                actualizar_grafico(resultados)
            else:
                fig.canvas.draw_idle()

        gain_slider.bind('<Motion>', actualizar)
        tamaño_slider.bind('<Motion>', actualizar)
        fig.canvas.mpl_connect('button_press_event', onclick)
        
        tamaño_actual = int(tamaño_slider.get())
        initial_x = (imagen_rgb.shape[1] // 2) - (tamaño_actual // 2)
        initial_y = (imagen_rgb.shape[0] // 2) - (tamaño_actual // 2)
        
        x, y = initial_x, initial_y
        
        rect = Rectangle((x, y), tamaño_actual, tamaño_actual, 
                                 linewidth=2, edgecolor='r', facecolor='none')
        ax_img.add_patch(rect)
        
        resultados_iniciales = calcular_estadisticas(SpectrlRad, x, y, tamaño_actual)
        mostrar_imagen.ultimos_resultados = resultados_iniciales
        actualizar_grafico(resultados_iniciales)

        frame_canvas = Frame(root, bg='black')
        frame_canvas.pack(side='top', fill='both', expand=True)

        canvas = FigureCanvasTkAgg(fig, master=frame_canvas)
        canvas.draw()
        canvas.get_tk_widget().pack(side='top', fill='both', expand=True)
        
        root.mainloop()

    procesar_archivo(Hypercubo)
def camera_spectral_characterization():

    archivos_dng = filedialog.askopenfilenames(
        title='Seleccionar archivos DNG',
        filetypes=[('Archivos DNG', '*.dng')]
    )

    if not archivos_dng:
        return

    # Crear un diccionario para guardar las imágenes procesadas
    img_group = {}

    for archivo_dng in archivos_dng:
        try:
            with rawpy.imread(archivo_dng) as raw:
                rgb_image = raw.postprocess(
                    use_camera_wb=False,
                    no_auto_bright=True,
                    output_color=rawpy.ColorSpace.raw,
                    output_bps=16,
                    user_flip=None,
                    bright=1.0,
                    exp_shift=0.0,
                    exp_preserve_highlights=0.0,
                    no_auto_scale=True,
                    demosaic_algorithm=rawpy.DemosaicAlgorithm.LINEAR,
                    half_size=False,
                    four_color_rgb=True,
                )

                #Separar canales 
                Red_Chan = rgb_image[:, :, 0]   # Canal Rojo
                Green_Chan = rgb_image[:, :, 1] # Canal Verde
                Blue_Chan = rgb_image[:, :, 2]  # Canal Azul

                #Linealizacion de datos de canlaes Rojo Verde y Azul
                Bit_Deph = 32768 #profundidad de bit de la camara para normalizar 15 bits bmcc

                #Linealizacion canal ROJO 

                Red_Channel = Red_Chan/Bit_Deph
                Red_Linealizado = 0.000154*Red_Channel**0 + 4.980773*Red_Channel**1 + -33.089923*Red_Channel**2 + 50.46265*Red_Channel**3 + 891.392437*Red_Channel**4 + -5393.570118*Red_Channel**5 + 11411.42521*Red_Channel**6 + -5572.995687*Red_Channel**7 + -12191.505797*Red_Channel**8 + 10645.501137*Red_Channel**9 + 9932.823316*Red_Channel**10 + -5897.091184*Red_Channel**11 + -8686.799344*Red_Channel**12 + 866.089369*Red_Channel**13 + -158.146135*Red_Channel**14 + 3191.268244*Red_Channel**15 + 15330.975132*Red_Channel**16 + -22187.517161*Red_Channel**17 + 7796.932702*Red_Channel**18

                #linealizacion canal VERDE 

                Green_Channel = Green_Chan/Bit_Deph   # Valor de la variable independiente x
                Green_Linealizado = 0.000128*Green_Channel**0 + 0.525119*Green_Channel**1 + 0.971448*Green_Channel**2 + -4.170861*Green_Channel**3 + -76.785095*Green_Channel**4 + 691.49049*Green_Channel**5 + -2199.95857*Green_Channel**6 + 2739.962047*Green_Channel**7 + 552.18417*Green_Channel**8 + -3982.702379*Green_Channel**9 + 832.101355*Green_Channel**10 + 3448.453904*Green_Channel**11 + -1774.80725*Green_Channel**12 + 1226.657657*Green_Channel**13 + -2793.745556*Green_Channel**14 + -311.832054*Green_Channel**15 + 2586.271932*Green_Channel**16 + -612.029346*Green_Channel**17 + -322.408645*Green_Channel**18

                #Linealizacion Canal AZUL 
      
                Blue_Channel = Blue_Chan/Bit_Deph    # Valor de la variable independiente x
                Blue_Linealizado = 7.3e-05*Blue_Channel**0 + 0.841745*Blue_Channel**1 + 6.20108*Blue_Channel**2 + -163.415178*Blue_Channel**3 + 1535.751643*Blue_Channel**4 + -7466.877718*Blue_Channel**5 + 20029.176054*Blue_Channel**6 + -26432.225318*Blue_Channel**7 + 3974.574083*Blue_Channel**8 + 27530.836173*Blue_Channel**9 + -10234.697575*Blue_Channel**10 + -27313.440578*Blue_Channel**11 + 632.234972*Blue_Channel**12 + 32613.555707*Blue_Channel**13 + 11355.494077*Blue_Channel**14 + -41228.243545*Blue_Channel**15 + 929.078005*Blue_Channel**16 + 23417.751572*Blue_Channel**17 + -9185.89192*Blue_Channel**18

                rgb_image = np.dstack((Red_Linealizado, Green_Linealizado, Blue_Linealizado))



                max_channel_image = np.max(rgb_image, axis=-1)
                nombre_archivo = os.path.basename(archivo_dng)
                nombre_variable = f"{nombre_archivo[:3]}_SP"
                img_group[nombre_variable] = max_channel_image
                print('Leido', nombre_archivo)
        except Exception as e:
            print(f"Se produjo un error al procesar la imagen {archivo_dng}: {e}")


        datasets = img_group

    if not datasets:
        messagebox.showerror("Error", "No se encontraron variables espectrales en el archivo.")
        return
    
    # Seleccionar archivo SpectroLuz
    spectroluz_path = filedialog.askopenfilename(title='Seleccionar archivo SpectroLuz', filetypes=[('CSV files', '*.csv')])
    if not spectroluz_path:
        return

    # Seleccionar archivo Transmitancia de Filtro
    filtro_path = filedialog.askopenfilename(title='Seleccionar archivo Transmitancia de Filtro', filetypes=[('CSV files', '*.csv')])
    if not filtro_path:
        return

    # Seleccionar archivo Transmitancia de Lente
    lente_path = filedialog.askopenfilename(title='Seleccionar archivo Transmitancia de Lente', filetypes=[('CSV files', '*.csv')])
    if not lente_path:
        return
    
    def csv_to_dict(file_path):
        data_dict = {}
        with open(file_path, mode='r', newline='') as file:
            csv_reader = csv.reader(file)
            for row in csv_reader:
                key = row[0]
                value = float(row[1])  # Convertir el valor a flotante
                data_dict[key] = value
        return data_dict


    # Cargar archivos CSV en diccionarios
    espectroluz = csv_to_dict(spectroluz_path)
    filtro = csv_to_dict(filtro_path)
    lente = csv_to_dict(lente_path)
    print(espectroluz)
    print(filtro)
    print(lente)

    # Mostrar los diccionarios para verificación
    print("EspectroLuz Diccionario:")
    print(espectroluz)
    print("\nFiltro Diccionario:")
    print(filtro)
    print("\nLente Diccionario:")
    print(lente)


    def update_image(gain):
        gain = float(gain)
        rgb_image_scaled = np.clip(rgb_image * gain, 0, 65535)
        plt.imshow(rgb_image_scaled / 65535)
        plt.title(f"{file_name} - Simulacion de imagen RGB ")
        plt.draw()

    def show_image():
        fig, ax = plt.subplots()
        rgb_image_scaled = np.clip(rgb_image, 0, 32768)
        ax.imshow(rgb_image_scaled / 32768)
        ax.set_title(f"{file_name}  - Simulacion de imagen RGB")
        plt.colorbar(ax.imshow(rgb_image_scaled / 32768))

        def onclick(event):
            x, y = int(event.xdata), int(event.ydata)
            if x is not None and y is not None:
                x_min, x_max = max(0, x-500), min(rgb_image.shape[1], x+500)
                y_min, y_max = max(0, y-500), min(rgb_image.shape[0], y+500)
                region_avg = {name: np.mean(data[y_min:y_max, x_min:x_max]) for name, data in datasets.items()}
                
                Norm_camera_values = {key: round(value / 32768.00000, 8) for key, value in region_avg.items()}

                NCVespluz= {key: Norm_camera_values[key] / espectroluz[key] for key in Norm_camera_values}
                TransmRes= {key: filtro[key] * lente[key] for key in filtro}
                TraSource ={key: TransmRes[key] * espectroluz[key] for key in TransmRes}
                #SpectralSens= {key: NCVespluz[key] / TransmRes[key] for key in NCVespluz}
                SpectralSens = {key: Norm_camera_values[key] / TraSource[key] for key in Norm_camera_values}

                display_averages(SpectralSens)
               
                print(SpectralSens)
                print(Norm_camera_values)


        cid = fig.canvas.mpl_connect('button_press_event', onclick)

        slider_root = tk.Tk()
        slider_root.title("Ajustar Ganancia")
        gain_slider = Scale(slider_root, from_=0.1, to=10, resolution=0.1, orient=tk.HORIZONTAL, length=400, label="Ganancia", command=lambda gain: update_image(gain))
        gain_slider.set(1)
        gain_slider.pack()
        plt.show()

    def display_averages(averages):
        avg_window = tk.Toplevel()
        avg_window.title("Promedios de Región normalizado")

        text = tk.Text(avg_window, height=20)
        for key, value in sorted(averages.items()):
            text.insert(tk.END, f"{key}: {value:.2f}\n")
        text.pack()

        def save_csv():
            save_path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
            if save_path:
                with open(save_path, mode='w', newline='') as file:
                    writer = csv.writer(file)
                    writer.writerow(["Variable", "Promedio"])
                    for key, value in sorted(averages.items()):
                        writer.writerow([key, value])
                plot_averages(averages)

        save_button = tk.Button(avg_window, text="Guardar CSV", command=save_csv)
        save_button.pack()

    def plot_averages(averages):
        names = sorted(averages.keys())
        values = [averages[name] for name in names]

        plt.figure()
        plt.plot(names, values, marker='o')
        plt.xlabel('Variable')
        plt.ylabel('Promedio')
        plt.title('Promedios de Variables')
        plt.xticks(rotation=90)
        plt.show()

    red_channel = datasets.get('650_SP')
    green_channel = datasets.get('550_SP')
    blue_channel = datasets.get('450_SP')

    if red_channel is None or green_channel is None or blue_channel is None:
        messagebox.showerror("Error", "No se encontraron todas las variables necesarias para la imagen RGB (650_SP, 550_SP, 450_SP).")
        return

    rgb_image = np.stack((red_channel, green_channel, blue_channel), axis=-1)
    file_name = 'SpectralChar'

    root = tk.Tk()
    root.withdraw()
    root.after(0, show_image)
    root.mainloop()



def main():
    root = tk.Tk()
    root.title("Hypercube Application")

    tk.Button(root, text="Create Hypercube", command=Crear_Hypercube).pack(pady=10)
    tk.Button(root, text="Open Hypercube", command=abrir_hypercube).pack(pady=10)
    tk.Button(root, text="Camera Spectral Calibration", command=camera_spectral_characterization).pack(pady=10)

    root.mainloop()

if __name__ == "__main__":
    main()
