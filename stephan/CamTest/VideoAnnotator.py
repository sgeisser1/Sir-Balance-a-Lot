import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import warnings
import os
warnings.filterwarnings('ignore')

class AngleComparator:
    def __init__(self, simulation_csv, detection_csv, save_dir='.'):
        """
        Initialize the angle comparator with CSV file paths.
        
        Args:
            simulation_csv (str): Path to simulation CSV file
            detection_csv (str): Path to detection CSV file
            save_dir (str): Directory to save output files
        """
        self.simulation_df = pd.read_csv(simulation_csv)
        self.detection_df = pd.read_csv(detection_csv)
        self.merged_df = None
        self.save_dir = save_dir
        self.detection_stats = {}
        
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
        
        # Prepare detection data and calculate detection statistics
        det_data_original = self.detection_df.copy()
        
        # Calculate detection statistics
        total_detections = len(det_data_original)
        successful_detections = len(det_data_original[det_data_original['detection_success'] == True])
        failed_detections = total_detections - successful_detections
        success_rate = (successful_detections / total_detections) * 100 if total_detections > 0 else 0
        
        self.detection_stats = {
            'total_frames': total_detections,
            'successful_detections': successful_detections,
            'failed_detections': failed_detections,
            'success_rate': success_rate
        }
        
        # Filter only successful detections
        det_data = det_data_original[det_data_original['detection_success'] == True].copy()
        
        if len(det_data) == 0:
            raise ValueError("No successful detections found in the detection data!")
        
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
        
        print(f"Detection Success Rate: {success_rate:.1f}% ({successful_detections}/{total_detections})")
        print(f"Failed detections: {failed_detections}")
        print(f"Successfully merged {len(self.merged_df)} data points for comparison")
        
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
        
        # Print detection success statistics
        print(f"\nDETECTION SUCCESS STATISTICS:")
        print(f"  Total Frames:        {self.detection_stats['total_frames']:8d}")
        print(f"  Successful:          {self.detection_stats['successful_detections']:8d}")
        print(f"  Failed:              {self.detection_stats['failed_detections']:8d}")
        print(f"  Success Rate:        {self.detection_stats['success_rate']:8.1f}%")
        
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
    
    def plot_error_analysis(self, figsize=(15, 10), save_plot=True):
        """
        Create comprehensive error analysis with box plots and other visualizations.
        
        Args:
            figsize (tuple): Figure size for plots
            save_plot (bool): Whether to save the plot
        """
        if self.merged_df is None:
            self.prepare_data()
            
        # Set up the plot style
        plt.style.use('seaborn-v0_8')
        fig, axes = plt.subplots(2, 3, figsize=figsize)
        fig.suptitle('Comprehensive Angle Detection Error Analysis', fontsize=16, fontweight='bold')
        
        # Prepare data for box plots
        error_data = pd.DataFrame({
            'Alpha Error (°)': self.merged_df['alpha_error_deg'],
            'Beta Error (°)': self.merged_df['beta_error_deg']
        })
        
        # Box plot comparison
        axes[0, 0].boxplot([self.merged_df['alpha_error_deg'], self.merged_df['beta_error_deg']], 
                          labels=['Alpha (Disk)', 'Beta (Rod)'],
                          patch_artist=True,
                          boxprops=dict(facecolor='lightblue', alpha=0.7),
                          medianprops=dict(color='red', linewidth=2))
        axes[0, 0].set_ylabel('Error (degrees)')
        axes[0, 0].set_title('Error Distribution Comparison')
        axes[0, 0].grid(True, alpha=0.3)
        axes[0, 0].axhline(y=0, color='black', linestyle='--', alpha=0.5)
        
        # Violin plot for more detailed distribution
        error_data_melted = pd.melt(error_data, var_name='Angle Type', value_name='Error (degrees)')
        sns.violinplot(data=error_data_melted, x='Angle Type', y='Error (degrees)', 
                      ax=axes[0, 1], palette=['lightcoral', 'lightgreen'])
        axes[0, 1].set_title('Detailed Error Distribution (Violin Plot)')
        axes[0, 1].grid(True, alpha=0.3)
        axes[0, 1].axhline(y=0, color='black', linestyle='--', alpha=0.5)
        
        # Absolute error comparison
        abs_alpha_error = np.abs(self.merged_df['alpha_error_deg'])
        abs_beta_error = np.abs(self.merged_df['beta_error_deg'])
        
        axes[0, 2].boxplot([abs_alpha_error, abs_beta_error], 
                          labels=['Alpha (Disk)', 'Beta (Rod)'],
                          patch_artist=True,
                          boxprops=dict(facecolor='orange', alpha=0.7),
                          medianprops=dict(color='red', linewidth=2))
        axes[0, 2].set_ylabel('Absolute Error (degrees)')
        axes[0, 2].set_title('Absolute Error Distribution')
        axes[0, 2].grid(True, alpha=0.3)
        
        # Error over time
        axes[1, 0].plot(self.merged_df['time'], abs_alpha_error, 
                       'b-', alpha=0.7, linewidth=1, label='Alpha')
        axes[1, 0].plot(self.merged_df['time'], abs_beta_error, 
                       'r-', alpha=0.7, linewidth=1, label='Beta')
        axes[1, 0].set_xlabel('Time (s)')
        axes[1, 0].set_ylabel('Absolute Error (degrees)')
        axes[1, 0].set_title('Absolute Error Evolution')
        axes[1, 0].legend()
        axes[1, 0].grid(True, alpha=0.3)
        
        # Cumulative distribution of errors
        alpha_sorted = np.sort(abs_alpha_error)
        beta_sorted = np.sort(abs_beta_error)
        alpha_cum = np.arange(1, len(alpha_sorted) + 1) / len(alpha_sorted) * 100
        beta_cum = np.arange(1, len(beta_sorted) + 1) / len(beta_sorted) * 100
        
        axes[1, 1].plot(alpha_sorted, alpha_cum, 'b-', linewidth=2, label='Alpha (Disk)')
        axes[1, 1].plot(beta_sorted, beta_cum, 'r-', linewidth=2, label='Beta (Rod)')
        axes[1, 1].set_xlabel('Absolute Error (degrees)')
        axes[1, 1].set_ylabel('Cumulative Percentage (%)')
        axes[1, 1].set_title('Cumulative Error Distribution')
        axes[1, 1].legend()
        axes[1, 1].grid(True, alpha=0.3)
        
        # Detection success rate and statistics summary
        axes[1, 2].axis('off')
        stats_text = f"""Detection Statistics:
        
Total Frames: {self.detection_stats['total_frames']}
Successful: {self.detection_stats['successful_detections']}
Failed: {self.detection_stats['failed_detections']}
Success Rate: {self.detection_stats['success_rate']:.1f}%

Alpha Error Summary:
Mean: {np.mean(abs_alpha_error):.2f}°
Median: {np.median(abs_alpha_error):.2f}°
95th percentile: {np.percentile(abs_alpha_error, 95):.2f}°

Beta Error Summary:
Mean: {np.mean(abs_beta_error):.2f}°
Median: {np.median(abs_beta_error):.2f}°
95th percentile: {np.percentile(abs_beta_error, 95):.2f}°"""
        
        axes[1, 2].text(0.05, 0.95, stats_text, transform=axes[1, 2].transAxes,
                       fontsize=10, verticalalignment='top', fontfamily='monospace',
                       bbox=dict(boxstyle='round', facecolor='lightgray', alpha=0.8))
        
        plt.tight_layout()
        
        if save_plot:
            # Ensure save directory exists
            os.makedirs(self.save_dir, exist_ok=True)
            plot_path = os.path.join(self.save_dir, 'angle_error_analysis.png')
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            print(f"Error analysis plot saved to: {plot_path}")
        
        plt.show()
        
        return fig
        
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
        
        # Ensure save directory exists
        os.makedirs(self.save_dir, exist_ok=True)
        full_path = os.path.join(self.save_dir, output_file)
        
        self.merged_df.to_csv(full_path, index=False)
        print(f"Results saved to {full_path}")

def main():
    """
    Main function to run the angle comparison analysis.
    Update the file paths below to point to your CSV files.
    """
    
    # Update these paths to your actual CSV files and save directory
    simulation_csv = "stephan/Input/100FPS.csv"  # Your simulation CSV file
    detection_csv = "stephan/detection_results/all_frames_100FPS_20250718_175701.csv"    # Your detection CSV file
    save_directory = "stephan/comparison"            # Directory to save outputs
    
    try:
        # Create comparator instance
        comparator = AngleComparator(simulation_csv, detection_csv, save_directory)
        
        # Prepare data
        print("Preparing and merging data...")
        comparator.prepare_data()
        
        # Print statistics
        print("\nCalculating and displaying statistics...")
        comparator.print_statistics()
        
        # Create comprehensive error analysis plot
        print("\nGenerating comprehensive error analysis...")
        comparator.plot_error_analysis(save_plot=True)
        
        # Create other visualizations
        print("\nGenerating additional plots...")
        comparator.plot_comparisons()
        comparator.plot_scatter_comparison()
        
        # Save results
        print("\nSaving results...")
        comparator.save_results()
        
        print(f"\nAnalysis complete! All outputs saved to: {save_directory}")
        
    except FileNotFoundError as e:
        print(f"Error: Could not find CSV file. Please check the file paths.")
        print(f"Expected files: {simulation_csv}, {detection_csv}")
    except Exception as e:
        print(f"Error during analysis: {str(e)}")

if __name__ == "__main__":
    main()