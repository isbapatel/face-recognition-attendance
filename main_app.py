import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import cv2
import face_recognition
import os
import numpy as np
from datetime import datetime
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import qrcode
from PIL import Image, ImageTk
# Import the offline/online logging functions from our previous script
# For simplicity, I'm putting them directly here.
import openpyxl
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# --- CONFIGURATION & GLOBAL VARIABLES ---
KNOWN_FACES_DIR = 'known_faces'
LOCAL_EXCEL_FILE = 'local_attendance.xlsx'
# This list will track students already marked present in the current session
already_marked_today = []

# --- OFFLINE/ONLINE DATA HANDLING ---
def log_to_excel(student_id, course_id="FacialRec"):
    """Saves attendance data to the local Excel file."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        workbook = openpyxl.load_workbook(LOCAL_EXCEL_FILE)
        sheet = workbook.active
    except FileNotFoundError:
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(['StudentID', 'CourseID', 'Timestamp'])
    
    sheet.append([student_id, course_id, timestamp])
    workbook.save(LOCAL_EXCEL_FILE)
    print(f"✅ Logged {student_id} to Excel.")

def sync_to_google_sheets():
    """Reads data from Excel and pushes it to Google Sheets."""
    try:
        scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
        creds = ServiceAccountCredentials.from_json_keyfile_name('credentials.json', scope)
        client = gspread.authorize(creds)
        
        google_sheet = client.open("Master_Attendance_Sheet").sheet1
        local_workbook = openpyxl.load_workbook(LOCAL_EXCEL_FILE)
        local_sheet = local_workbook.active
        
        records_to_sync = [row for row in local_sheet.iter_rows(min_row=2, values_only=True)]
        if not records_to_sync:
            print("☁️ No new records to sync.")
            return

        for record in records_to_sync:
            google_sheet.append_row(list(record))

        print(f"☁️ Synced {len(records_to_sync)} records!")
        local_sheet.delete_rows(2, local_sheet.max_row)
        local_workbook.save(LOCAL_EXCEL_FILE)
    except Exception as e:
        print(f"❌ Cloud Sync FAILED: {e}")

# --- MAIN APPLICATION CLASS ---
class AttendanceApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Automated Attendance System")
        self.root.geometry("1000x700")

        # Create Tab Control
        self.tabControl = ttk.Notebook(root)
        
        # --- Create Tabs ---
        self.tab_enroll = ttk.Frame(self.tabControl)
        self.tab_live = ttk.Frame(self.tabControl)
        self.tab_qr = ttk.Frame(self.tabControl)
        self.tab_analytics = ttk.Frame(self.tabControl)

        self.tabControl.add(self.tab_enroll, text='Enrollment')
        self.tabControl.add(self.tab_live, text='Live Attendance')
        self.tabControl.add(self.tab_qr, text='QR Backup')
        self.tabControl.add(self.tab_analytics, text='Analytics')
        self.tabControl.pack(expand=1, fill="both")
        
        # --- Populate Tabs ---
        self.setup_enrollment_tab()
        self.setup_live_attendance_tab()
        self.setup_qr_tab()
        self.setup_analytics_tab()

        self.video_capture = None
        self.known_face_encodings = []
        self.known_face_names = []
        self.load_known_faces()

    # --- TAB 1: ENROLLMENT ---
    def setup_enrollment_tab(self):
        label = ttk.Label(self.tab_enroll, text="Enroll New Student", font=("Arial", 16))
        label.pack(pady=20)
        
        self.student_id_entry = ttk.Entry(self.tab_enroll, width=30)
        self.student_id_entry.pack(pady=10)
        self.student_id_entry.insert(0, "Enter Student ID (e.g., 101_John_Doe)")
        
        capture_btn = ttk.Button(self.tab_enroll, text="Capture Photo", command=self.capture_photo)
        capture_btn.pack(pady=10)
        
    def capture_photo(self):
        student_id = self.student_id_entry.get()
        if not student_id or "Enter Student ID" in student_id:
            messagebox.showerror("Error", "Please enter a valid Student ID.")
            return

        cap = cv2.VideoCapture(0)
        messagebox.showinfo("Capture", "Camera will open. Press 'c' to capture the photo.")
        while True:
            ret, frame = cap.read()
            if not ret: break
            cv2.imshow('Capture Photo - Press "c" to capture, "q" to quit', frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('c'):
                filepath = os.path.join(KNOWN_FACES_DIR, f"{student_id}.jpg")
                cv2.imwrite(filepath, frame)
                messagebox.showinfo("Success", f"Photo saved for {student_id}!")
                self.load_known_faces() # Reload faces after new enrollment
                break
            elif key == ord('q'):
                break
        cap.release()
        cv2.destroyAllWindows()

    # --- TAB 2: LIVE ATTENDANCE ---
    def setup_live_attendance_tab(self):
        self.video_label = tk.Label(self.tab_live)
        self.video_label.pack(pady=10)
        
        start_btn = ttk.Button(self.tab_live, text="Start Camera", command=self.start_live_attendance)
        start_btn.pack(side=tk.LEFT, padx=10)
        
        stop_btn = ttk.Button(self.tab_live, text="Stop Camera", command=self.stop_live_attendance)
        stop_btn.pack(side=tk.LEFT, padx=10)

    def load_known_faces(self):
        self.known_face_encodings = []
        self.known_face_names = []
        print("Loading known faces...")
        for filename in os.listdir(KNOWN_FACES_DIR):
            if filename.endswith((".jpg", ".png")):
                image = face_recognition.load_image_file(os.path.join(KNOWN_FACES_DIR, filename))
                encodings = face_recognition.face_encodings(image)
                if encodings:
                    encoding = encodings[0]
                    self.known_face_encodings.append(encoding)
                    self.known_face_names.append(os.path.splitext(filename)[0])
        print(f"Loaded {len(self.known_face_names)} known faces.")

    def start_live_attendance(self):
        global already_marked_today
        already_marked_today = [] # Reset for a new session
        self.video_capture = cv2.VideoCapture(0)
        self.update_frame()

    def stop_live_attendance(self):
        if self.video_capture:
            self.video_capture.release()
            self.video_label.config(image='')
            cv2.destroyAllWindows()
            # On stop, try to sync everything that was logged
            sync_to_google_sheets()

    def update_frame(self):
        if self.video_capture is None or not self.video_capture.isOpened(): return
        
        ret, frame = self.video_capture.read()
        if ret:
            small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
            rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

            face_locations = face_recognition.face_locations(rgb_small_frame)
            face_encodings = face_recognition.face_encodings(rgb_small_frame, face_locations)

            for face_encoding, face_location in zip(face_encodings, face_locations):
                matches = face_recognition.compare_faces(self.known_face_encodings, face_encoding)
                name = "Unknown"

                face_distances = face_recognition.face_distance(self.known_face_encodings, face_encoding)
                best_match_index = np.argmin(face_distances)
                if matches[best_match_index]:
                    name = self.known_face_names[best_match_index]
                    
                    # LOGIC: If found, log attendance but only ONCE per session
                    if name not in already_marked_today:
                        log_to_excel(name)
                        already_marked_today.append(name)

                # Draw a box around the face
                top, right, bottom, left = [i * 4 for i in face_location]
                cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)
                cv2.putText(frame, name, (left + 6, bottom - 6), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 1)

            # Display the resulting image in Tkinter
            img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(img)
            imgtk = ImageTk.PhotoImage(image=img)
            self.video_label.imgtk = imgtk
            self.video_label.config(image=imgtk)

        self.root.after(10, self.update_frame) # Call this function again after 10ms

    # --- TAB 3: QR BACKUP ---
    def setup_qr_tab(self):
        gen_btn = ttk.Button(self.tab_qr, text="Generate Course QR Code", command=self.generate_qr)
        gen_btn.pack(pady=20)
        
        self.qr_label = tk.Label(self.tab_qr)
        self.qr_label.pack(pady=10)

    def generate_qr(self):
        course_id = simpledialog.askstring("Input", "Enter Course ID for QR Code:", parent=self.root)
        if course_id:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            data = f"{course_id},{timestamp}"
            
            qr_img = qrcode.make(data)
            qr_img = qr_img.resize((250, 250))
            
            self.qr_photo_img = ImageTk.PhotoImage(qr_img)
            self.qr_label.config(image=self.qr_photo_img)
            messagebox.showinfo("QR Generated", "QR Code is now displayed. Students can scan it.")
            # For simplicity, we assume students scan with a separate app.
            # Integrating scanning here is possible but adds complexity.

    # --- TAB 4: ANALYTICS ---
    def setup_analytics_tab(self):
        self.analytics_frame = tk.Frame(self.tab_analytics)
        self.analytics_frame.pack(pady=10, fill="both", expand=True)

        load_btn = ttk.Button(self.tab_analytics, text="Load & Show Analytics", command=self.show_analytics)
        load_btn.pack(pady=20)
        
    def show_analytics(self):
        # Clear previous chart
        for widget in self.analytics_frame.winfo_children():
            widget.destroy()

        try:
            df = pd.read_excel(LOCAL_EXCEL_FILE)
            df['Timestamp'] = pd.to_datetime(df['Timestamp'])
            df['Month'] = df['Timestamp'].dt.month_name()
            df['Date'] = df['Timestamp'].dt.date

            # --- Calculation: Monthly Attendance Percentage ---
            # Assuming 20 working days in a month for simplicity
            working_days_per_month = 20
            
            # Count unique days attended by each student per month
            attendance_counts = df.groupby(['Month', 'StudentID'])['Date'].nunique().reset_index()
            attendance_counts.rename(columns={'Date': 'DaysAttended'}, inplace=True)
            
            # Calculate percentage
            attendance_counts['Percentage'] = (attendance_counts['DaysAttended'] / working_days_per_month) * 100
            
            print("--- Monthly Attendance Report ---")
            print(attendance_counts)

            # --- Charting ---
            fig, ax = plt.subplots(figsize=(8, 5))
            
            # We'll plot the latest month's data
            latest_month = df['Month'].iloc[-1]
            chart_data = attendance_counts[attendance_counts['Month'] == latest_month]
            
            ax.bar(chart_data['StudentID'], chart_data['Percentage'], color='skyblue')
            ax.set_ylabel('Attendance Percentage (%)')
            ax.set_title(f'Attendance Percentage for {latest_month}')
            ax.set_xticklabels(chart_data['StudentID'], rotation=45, ha="right")
            plt.tight_layout()

            # Embed chart in Tkinter
            canvas = FigureCanvasTkAgg(fig, master=self.analytics_frame)
            canvas.draw()
            canvas.get_tk_widget().pack()

        except FileNotFoundError:
            messagebox.showerror("Error", f"{LOCAL_EXCEL_FILE} not found. Please log some attendance first.")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")

if __name__ == "__main__":
    root = tk.Tk()
    app = AttendanceApp(root)
    root.mainloop()