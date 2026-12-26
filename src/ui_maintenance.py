"""Kelime Öğren - bakım modu işlemleri (mixin)."""

import os
import tkinter as tk
from tkinter import messagebox, ttk

try:
    import tomllib as tomli
except ImportError:
    import tomli

import tomli_w

from .common import data_path, fit_window_to_screen, logger
from .error_analyzer import ErrorAnalyzer


class UiMaintenanceMixin:
    def show_maintenance_mode(self):
        toml_path = data_path("kelimeler.toml")
        if not os.path.exists(toml_path):
            messagebox.showwarning("Uyarı", "kelimeler.toml bulunamadı!")
            return
        
        maintenance_window = tk.Toplevel(self.root)
        maintenance_window.title("Bakım Modu")
        fit_window_to_screen(maintenance_window, 900, 600)
        maintenance_window.configure(bg="#f8f9fa")
        
        main_frame = tk.Frame(maintenance_window, bg="#f8f9fa", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        tk.Label(main_frame, text="🔧 Bakım Modu", font=("Arial", 16, "bold"), bg="#f8f9fa", fg="#2c3e50").pack(pady=(0, 10))
        tk.Label(main_frame, text="TOML: kelimeler.toml",
                 font=("Arial", 11), bg="#f8f9fa", fg="#7f8c8d").pack(pady=(0, 15))
        
        columns = ("select", "section_id", "toml_name", "sentence", "error_type", "details")
        tree = ttk.Treeview(main_frame, columns=columns, show="headings", height=15)
        tree.heading("select", text="✓")
        tree.heading("section_id", text="Section ID")
        tree.heading("toml_name", text="TOML")
        tree.heading("sentence", text="Cümle")
        tree.heading("error_type", text="Hata")
        tree.heading("details", text="Detay")
        tree.column("select", width=40)
        tree.column("section_id", width=130)
        tree.column("toml_name", width=80)
        tree.column("sentence", width=220)
        tree.column("error_type", width=100)
        tree.column("details", width=180)
        
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y", pady=(0, 15))
        tree.pack(fill="both", expand=True, pady=(0, 15))
        
        button_frame = tk.Frame(main_frame, bg="#f8f9fa")
        button_frame.pack(fill="x", pady=10)
        
        def start_analysis():
            error_analyzer = ErrorAnalyzer()
            errors = error_analyzer.scan_toml_file(toml_path)
            
            for item in tree.get_children():
                tree.delete(item)
            
            if not errors:
                tk.Label(main_frame, text="Hatalı analiz bulunamadı!", font=("Arial", 12), bg="#f8f9fa", fg="#27ae60").pack(pady=20)
                # Log kaydet - hata yok
                self._log_maintenance_action("scan", [], "Hata taraması: 0 hata bulundu")
                return
            
            # Hata raporunu log dosyasına kaydet
            error_summary = {}
            for err in errors:
                error_type = err['error_type']
                if error_type not in error_summary:
                    error_summary[error_type] = 0
                error_summary[error_type] += 1
            
            summary_str = ", ".join([f"{k}:{v}" for k, v in error_summary.items()])
            self._log_maintenance_action("scan", [e['section_id'] for e in errors], f"Hata taraması: {len(errors)} hata bulundu ({summary_str})")
            
            for error in errors:
                tree.insert("", "end", values=(
                    "☐", error['section_id'], error['toml_name'],
                    error['sentence'], error['error_type'], error['details']
                ))
        
        def get_selected_section_ids():
            selected_ids = []
            for item in tree.get_children():
                values = tree.item(item)['values']
                if values[0] == "☑":
                    selected_ids.append(values[1])
            return selected_ids
        
        def toggle_selection(event):
            item = tree.identify_row(event.y)
            if item:
                values = list(tree.item(item)['values'])
                values[0] = "☑" if values[0] == "☐" else "☐"
                tree.item(item, values=values)
        
        tree.bind("<Button-1>", toggle_selection)
        
        def delete_selected():
            selected_ids = get_selected_section_ids()
            if not selected_ids:
                messagebox.showwarning("Uyarı", "Seçim yok!")
                return
            if messagebox.askyesno("Onay", f"{len(selected_ids)} kayıt silinsin mi?"):
                self._delete_sections_from_toml(selected_ids, toml_path)
                maintenance_window.destroy()
                self.show_maintenance_mode()
        
        def fix_selected():
            selected_ids = get_selected_section_ids()
            if not selected_ids:
                messagebox.showwarning("Uyarı", "Seçim yok!")
                return
            
            success_count = 0
            for section_id in selected_ids:
                try:
                    data = self.data_loader._load_toml_safe(toml_path)
                    if not data or section_id not in data:
                        continue
                    sentence = data[section_id].get('original_sentence', '')
                    if not sentence:
                        continue
                    
                    response = self.data_loader.ai_assistant.generate_enhanced_sentence_analysis(sentence)
                    if not response:
                        logger.error(f"Section {section_id}: AI yanıt alınamadı")
                        continue
                    
                    try:
                        import tomli as tomllib
                        parsed_response = tomllib.loads(response)
                    except (tomllib.TOMLDecodeError, ValueError, TypeError) as e:
                        logger.error(f"Section {section_id}: TOML parse hatası: {e}")
                        continue
                    
                    if not parsed_response:
                        logger.error(f"Section {section_id}: Boş TOML yanıtı")
                        continue
                    
                    del data[section_id]
                    data.update(parsed_response)
                    
                    with open(toml_path, 'wb') as f:
                        tomli_w.dump(data, f)
                    success_count += 1
                    logger.info(f"Section {section_id} başarıyla düzeltildi")
                except Exception as e:
                    logger.error(f"Section {section_id} düzeltme hatası: {e}", exc_info=True)
            
            # Log kaydet
            if success_count > 0:
                self._log_maintenance_action("fix", selected_ids[:success_count], f"Bakım modu: {success_count} kayıt yeniden analiz edildi")
            messagebox.showinfo("Sonuç", f"{success_count}/{len(selected_ids)} kayıt başarıyla düzeltildi.")
            maintenance_window.destroy()
            self.show_maintenance_mode()
        
        tk.Button(button_frame, text="Analize Başla", command=start_analysis, bg="#27ae60", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Seçilenleri Düzel", command=fix_selected, bg="#3498db", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Seçilenleri Sil", command=delete_selected, bg="#e74c3c", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Kapat", command=maintenance_window.destroy, bg="#95a5a6", fg="white").pack(side=tk.RIGHT, padx=5)

    def _log_maintenance_action(self, action: str, section_ids: list, details: str = ""):
        """Bakım modu işlemlerini log dosyasına kaydet"""
        try:
            import time
            log_path = data_path("maintenance_log.toml")
            
            # Mevcut logu oku veya yeni oluştur
            log_data = {}
            if os.path.exists(log_path):
                try:
                    with open(log_path, 'rb') as f:
                        log_data = tomli.load(f)
                except (tomli.TOMLDecodeError, OSError, FileNotFoundError):
                    log_data = {}
            
            # Yeni log entry oluştur
            timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
            log_key = f"log_{timestamp}"
            log_data[log_key] = {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "action": action,
                "section_ids": section_ids,
                "count": len(section_ids),
                "details": details
            }
            
            # Kaydet
            with open(log_path, 'wb') as f:
                tomli_w.dump(log_data, f)
            
            logger.info(f"📝 Bakım logu kaydedildi: {action} - {len(section_ids)} kayıt")
        except Exception as e:
            logger.error(f"Bakım logu kaydetme hatası: {e}")

    def _delete_sections_from_toml(self, section_ids: list, toml_path: str):
        try:
            data = self.data_loader._load_toml_safe(toml_path)
            if not data:
                return
            for sid in section_ids:
                if sid in data:
                    del data[sid]
            import tempfile
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(toml_path), suffix='.tmp')
            try:
                with os.fdopen(fd, 'wb') as f:
                    tomli_w.dump(data, f)
                os.replace(tmp_path, toml_path)
                self._log_maintenance_action("delete", section_ids, "Bakım modu: hatalı kayıtlar silindi")
                messagebox.showinfo("Başarılı", f"{len(section_ids)} kayıt silindi.")
            except (OSError, PermissionError, IOError) as e:
                import contextlib
                with contextlib.suppress(OSError):
                    os.unlink(tmp_path)
                logger.error(f"Kayıt silme hatası: {e}")
                messagebox.showerror("Hata", f"Kayıt silinirken hata: {e}")
        except (OSError, tomli.TOMLDecodeError) as e:
            logger.error(f"TOML silme hatası: {e}")
