import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import warnings
warnings.filterwarnings('ignore')

class AngleComparator:
    def __init__(self, simulation_csv, detection_csv):
        """
        Initialize the angle comparator with CSV file paths.
        
        Args:
            simulation_csv (str): Path to simulation CSV file
            detection_csv (str): Path to detection CSV file
        """
        self.simulation_df = pd.read_csv(simulation_csv)
        self.detection_df = pd.read_csv(detection_csv)
        self.merged_df = None
        
    def normalize_angle(self, angle):
        """
        Normalize angle to [0, 2π] range.
        
        Args:
            angle (float or array): Angle(s) in radians
            
        Returns:
            float or array: Normalized angle(s)
        """
        return angle % (2 * np.pi)
    
    def angle_difference(self, a1, a2):
        """
        Calculate the shortest angular distance between two angles.
        
        Args:
            a1, a2 (float or array): Angles in radians
            
        Returns:
            float or array: Angular difference in range [-π, π]
        """
        diff = a1 - a2
        return (diff + np.pi) % (2 * np.pi) - np.pi
    
    def degrees_to_radians(self, degrees):
        """Convert degrees to radians."""
        return degrees * np.pi / 180
    
    def radians_to_degrees(self, radians):
        """Convert radians to degrees."""
        return radians * 180 / np.pi
    
    def prepare_data(self):
        """
        Prepare and merge the simulation and detection data.
        Handles time alignment and angle normalization.
        """
        # Prepare simulation data
        sim_data = self.simulation_df.copy()
        
        # Normalize simulation angles to [0, 2π]
        sim_data['alpha_normalized'] = self.normalize_angle(sim_data['alpha'])
        sim_data['beta_normalized'] = self.normalize_angle(sim_data['beta'])
        
        # Prepare detection data
        det_data = self.detection_df.copy()
        
        # Filter only successful detections
        det_data = det_data[det_data['detection_success'] == True].copy()
        
        # Convert detection angles from degrees to radians if needed
        # Assuming detection angles are in radians based on the values shown
        det_data['disk_angle_normalized'] = self.normalize_angle(det_data['disk_angle'])
        det_data['rod_angle_normalized'] = self.normalize_angle(det_data['rod_angle'])
        
        # Create a time-based index for alignment
        # Assuming frame_id corresponds to time steps
        det_data['time_estimate'] = (det_data['frame_id'] - 1) * 0.01  # 10ms intervals
        
        # Merge datasets based on time
        # Find closest time matches
        merged_data = []
        
        for _, det_row in det_data.iterrows():
            det_time = det_row['time_estimate']
            
            # Find closest simulation time
            time_diffs = np.abs(sim_data['time'] - det_time)
            closest_idx = time_diffs.idxmin()
            sim_row = sim_data.loc[closest_idx]
            
            # Only include if time difference is reasonable (within 1ms)
            if time_diffs[closest_idx] <= 0.001:
                merged_data.append({
                    'time': sim_row['time'],
                    'frame_id': det_row['frame_id'],
                    'sim_alpha': sim_row['alpha_normalized'],
                    'sim_beta': sim_row['beta_normalized'],
                    'det_disk_angle': det_row['disk_angle_normalized'],
                    'det_rod_angle': det_row['rod_angle_normalized'],
                    'sim_alpha_raw': sim_row['alpha'],
                    'sim_beta_raw': sim_row['beta'],
                    'det_disk_angle_raw': det_row['disk_angle'],
                    'det_rod_angle_raw': det_row['rod_angle']
                })
        
        self.merged_df = pd.DataFrame(merged_data)
        
        if len(self.merged_df) == 0:
            raise ValueError("No matching data points found between simulation and detection!")
        
        # Calculate angle differences
        self.merged_df['alpha_error'] = self.angle_difference(
            self.merged_df['det_disk_angle'], 
            self.merged_df['sim_alpha']
        )
        self.merged_df['beta_error'] = self.angle_difference(
            self.merged_df['det_rod_angle'], 
            self.merged_df['sim_beta']
        )
        
        # Convert errors to degrees for easier interpretation
        self.merged_df['alpha_error_deg'] = self.radians_to_degrees(self.merged_df['alpha_error'])
        self.merged_df['beta_error_deg'] = self.radians_to_degrees(self.merged_df['beta_error'])
        
        print(f"Successfully merged {len(self.merged_df)} data points")
        
    def calculate_statistics(self):
        """
        Calculate comprehensive statistics for angle detection performance.
        
        Returns:
            dict: Dictionary containing various statistics
        """
        if self.merged_df is None:
            self.prepare_data()
            
        stats_dict = {}
        
        # Alpha (disk_angle) statistics
        alpha_errors = self.merged_df['alpha_error_deg']
        stats_dict['alpha'] = {
            'mean_error_deg': np.mean(alpha_errors),
            'std_error_deg': np.std(alpha_errors),
            'rmse_deg': np.sqrt(np.mean(alpha_errors**2)),
            'mae_deg': np.mean(np.abs(alpha_errors)),
            'max_error_deg': np.max(np.abs(alpha_errors)),
            'median_error_deg': np.median(alpha_errors),
            'q25_error_deg': np.percentile(alpha_errors, 25),
            'q75_error_deg': np.percentile(alpha_errors, 75),
            'correlation': stats.pearsonr(
                self.merged_df['sim_alpha'], 
                self.merged_df['det_disk_angle']
            )[0]
        }
        
        # Beta (rod_angle) statistics
        beta_errors = self.merged_df['beta_error_deg']
        stats_dict['beta'] = {
            'mean_error_deg': np.mean(beta_errors),
            'std_error_deg': np.std(beta_errors),
            'rmse_deg': np.sqrt(np.mean(beta_errors**2)),
            'mae_deg': np.mean(np.abs(beta_errors)),
            'max_error_deg': np.max(np.abs(beta_errors)),
            'median_error_deg': np.median(beta_errors),
            'q25_error_deg': np.percentile(beta_errors, 25),
            'q75_error_deg': np.percentile(beta_errors, 75),
            'correlation': stats.pearsonr(
                self.merged_df['sim_beta'], 
                self.merged_df['det_rod_angle']
            )[0]
        }
        
        return stats_dict
    
    def print_statistics(self):
        """Print formatted statistics."""
        stats = self.calculate_statistics()
        
        print("="*80)
        print("ANGLE DETECTION PERFORMANCE STATISTICS")
        print("="*80)
        
        for angle_name, angle_stats in stats.items():
            angle_display = "Alpha (Disk Angle)" if angle_name == 'alpha' else "Beta (Rod Angle)"
            print(f"\n{angle_display}:")
            print(f"  Mean Error:        {angle_stats['mean_error_deg']:8.3f}°")
            print(f"  Standard Deviation: {angle_stats['std_error_deg']:8.3f}°")
            print(f"  RMSE:              {angle_stats['rmse_deg']:8.3f}°")
            print(f"  MAE:               {angle_stats['mae_deg']:8.3f}°")
            print(f"  Maximum Error:     {angle_stats['max_error_deg']:8.3f}°")
            print(f"  Median Error:      {angle_stats['median_error_deg']:8.3f}°")
            print(f"  25th Percentile:   {angle_stats['q25_error_deg']:8.3f}°")
            print(f"  75th Percentile:   {angle_stats['q75_error_deg']:8.3f}°")
            print(f"  Correlation:       {angle_stats['correlation']:8.3f}")
    
    def plot_comparisons(self, figsize=(15, 12)):
        """
        Create comprehensive visualization plots.
        
        Args:
            figsize (tuple): Figure size for plots
        """
        if self.merged_df is None:
            self.prepare_data()
            
        fig, axes = plt.subplots(3, 2, figsize=figsize)
        fig.suptitle('Angle Detection Performance Analysis', fontsize=16, fontweight='bold')
        
        # Time series comparison
        axes[0, 0].plot(self.merged_df['time'], self.radians_to_degrees(self.merged_df['sim_alpha']), 
                       'b-', label='Simulation Alpha', linewidth=2)
        axes[0, 0].plot(self.merged_df['time'], self.radians_to_degrees(self.merged_df['det_disk_angle']), 
                       'r--', label='Detected Disk Angle', linewidth=2)
        axes[0, 0].set_xlabel('Time (s)')
        axes[0, 0].set_ylabel('Alpha/Disk Angle (degrees)')
        axes[0, 0].set_title('Alpha Angle Comparison Over Time')
        axes[0, 0].legend()
        axes[0, 0].grid(True, alpha=0.3)
        
        axes[0, 1].plot(self.merged_df['time'], self.radians_to_degrees(self.merged_df['sim_beta']), 
                       'b-', label='Simulation Beta', linewidth=2)
        axes[0, 1].plot(self.merged_df['time'], self.radians_to_degrees(self.merged_df['det_rod_angle']), 
                       'r--', label='Detected Rod Angle', linewidth=2)
        axes[0, 1].set_xlabel('Time (s)')
        axes[0, 1].set_ylabel('Beta/Rod Angle (degrees)')
        axes[0, 1].set_title('Beta Angle Comparison Over Time')
        axes[0, 1].legend()
        axes[0, 1].grid(True, alpha=0.3)
        
        # Error time series
        axes[1, 0].plot(self.merged_df['time'], self.merged_df['alpha_error_deg'], 
                       'g-', linewidth=2)
        axes[1, 0].set_xlabel('Time (s)')
        axes[1, 0].set_ylabel('Alpha Error (degrees)')
        axes[1, 0].set_title('Alpha Detection Error Over Time')
        axes[1, 0].grid(True, alpha=0.3)
        axes[1, 0].axhline(y=0, color='k', linestyle='--', alpha=0.5)
        
        axes[1, 1].plot(self.merged_df['time'], self.merged_df['beta_error_deg'], 
                       'g-', linewidth=2)
        axes[1, 1].set_xlabel('Time (s)')
        axes[1, 1].set_ylabel('Beta Error (degrees)')
        axes[1, 1].set_title('Beta Detection Error Over Time')
        axes[1, 1].grid(True, alpha=0.3)
        axes[1, 1].axhline(y=0, color='k', linestyle='--', alpha=0.5)
        
        # Error histograms
        axes[2, 0].hist(self.merged_df['alpha_error_deg'], bins=30, alpha=0.7, 
                       color='blue', edgecolor='black')
        axes[2, 0].set_xlabel('Alpha Error (degrees)')
        axes[2, 0].set_ylabel('Frequency')
        axes[2, 0].set_title('Alpha Error Distribution')
        axes[2, 0].axvline(x=0, color='r', linestyle='--', linewidth=2)
        axes[2, 0].grid(True, alpha=0.3)
        
        axes[2, 1].hist(self.merged_df['beta_error_deg'], bins=30, alpha=0.7, 
                       color='orange', edgecolor='black')
        axes[2, 1].set_xlabel('Beta Error (degrees)')
        axes[2, 1].set_ylabel('Frequency')
        axes[2, 1].set_title('Beta Error Distribution')
        axes[2, 1].axvline(x=0, color='r', linestyle='--', linewidth=2)
        axes[2, 1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.show()
        
    def plot_scatter_comparison(self, figsize=(12, 5)):
        """
        Create scatter plots showing correlation between simulation and detection.
        
        Args:
            figsize (tuple): Figure size for plots
        """
        if self.merged_df is None:
            self.prepare_data()
            
        fig, axes = plt.subplots(1, 2, figsize=figsize)
        fig.suptitle('Simulation vs Detection Scatter Plots', fontsize=14, fontweight='bold')
        
        # Alpha scatter plot
        axes[0].scatter(self.radians_to_degrees(self.merged_df['sim_alpha']), 
                       self.radians_to_degrees(self.merged_df['det_disk_angle']), 
                       alpha=0.6, c='blue')
        
        # Perfect correlation line
        alpha_min = min(self.radians_to_degrees(self.merged_df['sim_alpha']).min(),
                       self.radians_to_degrees(self.merged_df['det_disk_angle']).min())
        alpha_max = max(self.radians_to_degrees(self.merged_df['sim_alpha']).max(),
                       self.radians_to_degrees(self.merged_df['det_disk_angle']).max())
        axes[0].plot([alpha_min, alpha_max], [alpha_min, alpha_max], 'r--', linewidth=2, label='Perfect correlation')
        
        axes[0].set_xlabel('Simulation Alpha (degrees)')
        axes[0].set_ylabel('Detected Disk Angle (degrees)')
        axes[0].set_title('Alpha: Simulation vs Detection')
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)
        
        # Beta scatter plot
        axes[1].scatter(self.radians_to_degrees(self.merged_df['sim_beta']), 
                       self.radians_to_degrees(self.merged_df['det_rod_angle']), 
                       alpha=0.6, c='orange')
        
        # Perfect correlation line
        beta_min = min(self.radians_to_degrees(self.merged_df['sim_beta']).min(),
                      self.radians_to_degrees(self.merged_df['det_rod_angle']).min())
        beta_max = max(self.radians_to_degrees(self.merged_df['sim_beta']).max(),
                      self.radians_to_degrees(self.merged_df['det_rod_angle']).max())
        axes[1].plot([beta_min, beta_max], [beta_min, beta_max], 'r--', linewidth=2, label='Perfect correlation')
        
        axes[1].set_xlabel('Simulation Beta (degrees)')
        axes[1].set_ylabel('Detected Rod Angle (degrees)')
        axes[1].set_title('Beta: Simulation vs Detection')
        axes[1].legend()
        axes[1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.show()
    
    def save_results(self, output_file='angle_comparison_results.csv'):
        """
        Save the merged comparison data to a CSV file.
        
        Args:
            output_file (str): Output filename
        """
        if self.merged_df is None:
            self.prepare_data()
            
        self.merged_df.to_csv(output_file, index=False)
        print(f"Results saved to {output_file}")

def main():
    """
    Main function to run the angle comparison analysis.
    Update the file paths below to point to your CSV files.
    """
    
    # Update these paths to your actual CSV files
    simulation_csv = "stephan/Input/100FPS.csv"  # Your simulation CSV file
    detection_csv = "stephan/detection_results/all_frames_100FPS_20250718_175701.csv"    # Your detection CSV file
    
    try:
        # Create comparator instance
        comparator = AngleComparator(simulation_csv, detection_csv)
        
        # Prepare data
        print("Preparing and merging data...")
        comparator.prepare_data()
        
        # Print statistics
        print("\nCalculating and displaying statistics...")
        comparator.print_statistics()
        
        # Create visualizations
        print("\nGenerating plots...")
        comparator.plot_comparisons()
        comparator.plot_scatter_comparison()
        
        # Save results
        print("\nSaving results...")
        comparator.save_results()
        
        print("\nAnalysis complete!")
        
    except FileNotFoundError as e:
        print(f"Error: Could not find CSV file. Please check the file paths.")
        print(f"Expected files: {simulation_csv}, {detection_csv}")
    except Exception as e:
        print(f"Error during analysis: {str(e)}")

if __name__ == "__main__":
    main()