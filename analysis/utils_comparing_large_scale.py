import matplotlib.pyplot as plt
import warnings

warnings.filterwarnings("ignore", category=FutureWarning) # don't warn us about future package conflicts

import xarray as xr
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.colors import BoundaryNorm
import cartopy.crs as ccrs
import cartopy.feature as cf
import mycolors as mycmap

import healpy as hp
import helper_2d_sample as helper
from scipy.ndimage import gaussian_filter
from matplotlib.colors import LogNorm, SymLogNorm, Normalize


def fix_coords(ds, lat_dim="lat", lon_dim="lon", roll=False):
    """
    Fix coordinates in a dataset:
    1. Convert longitude from -180/+180 to 0-360 range (optional)
    2. Roll dataset to start at longitude 0 (optional)
    3. Ensure coordinates are in ascending order
    
    Parameters:
    -----------
    ds : xarray.Dataset or xarray.DataArray
        Dataset with lat/lon coordinates
    lat_dim : str, optional
        Name of latitude dimension, default "lat"
    lon_dim : str, optional
        Name of longitude dimension, default "lon"
    roll : bool, optional, default=False
        If True, convert longitude from -180/+180 to 0-360, and roll the dataset to start at longitude 0
        
    Returns:
    --------
    xarray.Dataset or xarray.DataArray
        Dataset with fixed coordinates
    """
    if roll:
        # Find where longitude crosses from negative to positive (approx. where lon=0)
        lon_0_index = (ds[lon_dim] < 0).sum().item()
        
        # Create indexers for the roll
        lon_indices = np.roll(np.arange(ds.sizes[lon_dim]), -lon_0_index)
        
        # Roll dataset and convert longitudes to 0-360 range
        ds = ds.isel({lon_dim: lon_indices})
        lon360 = xr.where(ds[lon_dim] < 0, ds[lon_dim] + 360, ds[lon_dim])
        ds = ds.assign_coords({lon_dim: lon360})
    
    # Ensure latitude and longitude are in ascending order if needed
    if np.all(np.diff(ds[lat_dim].values) < 0):
        ds = ds.isel({lat_dim: slice(None, None, -1)})
    if np.all(np.diff(ds[lon_dim].values) < 0):
        ds = ds.isel({lon_dim: slice(None, None, -1)})
    
    return ds

def is_valid(ds, tolerance=0.1):
    """
    Limit extrapolation distance to a certain tolerance.
    This is useful for preventing extrapolation of regional data to global HEALPix grid.

    Args:
        ds (xarray.Dataset):
            The dataset containing latitude and longitude coordinates.
        tolerance (float): default=0.1
            The maximum allowed distance in [degrees] for extrapolation.

    Returns:
        xarray.DataSet.
    """
    return (np.abs(ds.lat - ds.lat_hp) < tolerance) & (np.abs(ds.lon - ds.lon_hp) < tolerance)
    

def calculate_healpix_tolerance(zoom_level):
    """
    Calculate appropriate tolerance for is_valid function based on HEALPix zoom level.
    Returns approximately one grid cell size in degrees.
    
    Args:
        zoom_level (int): HEALPix zoom level
        
    Returns:
        float: Tolerance in degrees
    """
    # Calculate nside from zoom level (nside = 2^zoom)
    # nside determines HEALPix resolution - each increase in zoom doubles the resolution
    nside = 2 ** zoom_level
    
    # Calculate approximate pixel size in degrees
    # Mathematical derivation:
    # - Sphere has total area of 4π steradians (= 4π × (180/π)² sq. degrees)
    # - HEALPix divides sphere into 12 × nside² equal-area pixels
    # - Each pixel has area = 4π × (180/π)² / (12 × nside²) sq. degrees
    # - Linear size = √(pixel area) ≈ 58.6 / nside degrees
    # This gives approximately the angular width of one HEALPix cell
    pixel_size_degrees = 58.6 / nside
    
    return pixel_size_degrees

def regrid_healpix(data, from_zoom, to_zoom):
    """
    Regrid HEALPix data from one zoom level to another.
    
    Args:
        data (xarray.DataArray): HEALPix data with 'cell' dimension
        from_zoom (int): Source zoom level
        to_zoom (int): Target zoom level
        
    Returns:
        xarray.DataArray: Regridded data at target zoom level
    """
    
    
    nside_from = 2 ** from_zoom
    nside_to = 2 ** to_zoom
    
    if from_zoom == to_zoom:
        return data
    elif from_zoom > to_zoom:
        # Downsampling: higher resolution to lower resolution
        # Use ud_grade which averages pixels
        regridded_values = hp.ud_grade(data.values, nside_out=nside_to, order_in='NEST', order_out='NEST')
        
        # Create new coordinates for the target resolution
        ncells_to = 12 * nside_to ** 2
        new_cells = np.arange(ncells_to)
        
        # Calculate lat/lon for new cells
        theta, phi = hp.pix2ang(nside_to, new_cells, nest=True, lonlat=False)
        lon_new = np.rad2deg(phi)
        lat_new = 90 - np.rad2deg(theta)
        
        # Create new DataArray
        result = data.copy()
        result = result.isel(cell=slice(0, ncells_to))  # Resize
        result.values = regridded_values
        result = result.assign_coords({
            'cell': new_cells,
            'lon': ('cell', lon_new),
            'lat': ('cell', lat_new)
        })
        
        return result
    else:
        # Upsampling: lower resolution to higher resolution
        # This is generally not recommended as it doesn't add information
        raise ValueError(f"Upsampling from zoom {from_zoom} to {to_zoom} is not recommended. "
                        "Consider downsampling higher resolution data instead.")

def convert_monthly_mm_to_mm_day(monthly_precip_da: xr.DataArray, time_coord: str = 'time') -> xr.DataArray:
    """
    Converts a DataArray of monthly accumulated precipitation (mm)
    to a DataArray of daily average precipitation (mm/day).

    Args:
        monthly_precip_da: The xarray DataArray containing monthly total
                           precipitation data (units: mm).
        time_coord: The name of the time coordinate (default: 'time').

    Returns:
        An xarray DataArray with precipitation in mm/day.
    """
    # Check if the time coordinate exists
    if time_coord not in monthly_precip_da.coords:
        raise ValueError(f"Time coordinate '{time_coord}' not found in DataArray.")
        
    # Get the number of days in each month from the time coordinate
    # This creates a new DataArray (aligned to the time dimension)
    # containing the number of days for each month (e.g., 31, 28, 31...)
    days_in_month = monthly_precip_da[time_coord].dt.days_in_month

    # Divide the monthly total by the number of days in the month.
    # xarray automatically broadcasts 'days_in_month' to match the
    # dimensions of 'monthly_precip_da' (e.g., time, lat, lon).
    daily_precip_da = monthly_precip_da / days_in_month

    # --- Update Attributes ---
    # Copy original attributes
    daily_precip_da.attrs = monthly_precip_da.attrs.copy()
    
    # Update units and add a description
    daily_precip_da.attrs['units'] = 'mm/day'
    daily_precip_da.attrs['description'] = 'Converted from monthly total (mm) to daily average (mm/day).'
    
    # Update the name of the DataArray
    if monthly_precip_da.name:
        daily_precip_da.name = f"{monthly_precip_da.name}_daily_avg"

    return daily_precip_da



######################################################################################
######################################################################################
######################################## PLOTS #######################################
######################################################################################

def plot_map_single(var, ax, projection=None, extent=None, colorbar_label="", title="", 
                   add_lat_lines=False, **kwargs):
    """
    Single map plotting function for use in subplots
    
    Parameters:
    -----------
    var: data set
    ax: matplotlib axis object
    projection: cartopy projection (optional, will use ax projection if None)
    extent: map extent
    colorbar_label: label for the colorbar
    title: title string
    add_lat_lines: if True, add horizontal lines at 30N and 30S
    **kwargs: get passed to imshow
    
    Returns:
    --------
    imsh: image object for colorbar creation
    """
    if extent is not None:
        ax.set_extent(extent, crs=ccrs.PlateCarree())
    else:
        ax.set_global()
    
    varmap = helper.get_nn_data(var, ax=ax)
    imsh = ax.imshow(
        varmap, extent=ax.get_xlim() + ax.get_ylim(), origin="lower", **kwargs
    )
    ax.add_feature(cf.COASTLINE, linewidth=0.8)
    
    # Add latitude lines at 30N and 30S
    if add_lat_lines:
        import numpy as np
        lons_line = np.linspace(-180, 180, 100)
        ax.plot(lons_line, np.full_like(lons_line, 30), 
               transform=ccrs.PlateCarree(), 
               color='gray', linewidth=1, alpha=0.7, linestyle='--')
        ax.plot(lons_line, np.full_like(lons_line, -30), 
               transform=ccrs.PlateCarree(), 
               color='gray', linewidth=1, alpha=0.7, linestyle='--')
    
    ax.set_title(title, fontsize=10)
    return imsh

def plot_map_diff_single(var, ref, ax, extent=None, title="", add_lat_lines=False, **kwargs):
    """
    Single difference map plotting function for use in subplots
    """
    if extent is not None:
        ax.set_extent(extent, crs=ccrs.PlateCarree())
    else:
        ax.set_global()
    
    varmap = helper.get_nn_data(var, ax=ax)
    refmap = helper.get_nn_data(ref, ax=ax)
    imsh = ax.imshow(
        varmap - refmap, extent=ax.get_xlim() + ax.get_ylim(), origin="lower", **kwargs
    )
    ax.add_feature(cf.COASTLINE, linewidth=0.8)
    
    # Add latitude lines at 30N and 30S
    if add_lat_lines:
        import numpy as np
        lons_line = np.linspace(-180, 180, 100)
        ax.plot(lons_line, np.full_like(lons_line, 30), 
               transform=ccrs.PlateCarree(), 
               color='gray', linewidth=1, alpha=0.7, linestyle='--')
        ax.plot(lons_line, np.full_like(lons_line, -30), 
               transform=ccrs.PlateCarree(), 
               color='gray', linewidth=1, alpha=0.7, linestyle='--')
    
    ax.set_title(title, fontsize=10)
    return imsh



def plot_anomalies(datasets, dataset_names, ref_idx=0, colorbar_label="", 
                         suptitle="", extent=None, figsize=(15, 8), add_lat_lines=True, draw_regions=None,
                         show_spread=True, vmax_spread=None, norm_type='linear', linthresh=1.0, custom_levels=None, **kwargs):
    """
    Scenario 1: All subplots showing their mean values with one shared colorbar
    
    Parameters:
    -----------
    datasets: list of datasets
    dataset_names: list of names for each dataset
    ref_idx: index of reference dataset (default: 0)
    colorbar_label: label for the colorbar
    suptitle: super title for the entire figure
    extent: map extent
    figsize: figure size
    show_spread: if True, add a subplot showing model spread (std dev) in the last empty position
    vmax_spread: maximum value for spread colorbar
    norm_type: 'linear', 'log', 'symlog' (symmetric log for data with pos/neg values) or 'custom' (for discrete levels)
    linthresh: For symlog, the range within which the plot is linear (default: 1.0)
    **kwargs: passed to imshow
    """
    
    
    projection = ccrs.Robinson(central_longitude=-135.5808361)
    model_datasets = [datasets[i] for i in range(len(datasets)) if i != ref_idx]
    model_names = [dataset_names[i] for i in range(len(dataset_names)) if i != ref_idx]
    n_models = len(model_datasets)
    
    # Calculate grid dimensions
    ncols = 3 if n_models > 4 else min(n_models, 3)
    nrows = (n_models + ncols - 1) // ncols
    
    fig, axes = plt.subplots(
        nrows, ncols, figsize=figsize, 
        subplot_kw={"projection": projection}, 
        constrained_layout=True
    )
    
    if n_models == 1:
        axes = [axes]
    elif nrows == 1:
        axes = axes
    else:
        axes = axes.flatten()

    ref_dataset = datasets[ref_idx]
    ref_name = dataset_names[ref_idx]
    
    # Calculate global vmin/vmax for consistent colorbar
    if 'vmin' not in kwargs or 'vmax' not in kwargs:
        all_diffs = []
        for dataset in model_datasets:
            var_map = helper.get_nn_data(dataset, ax=None)
            ref_map = helper.get_nn_data(ref_dataset, ax=None)
            if var_map is not None and ref_map is not None:
                diff_data = (var_map - ref_map).flatten()
                all_diffs.extend(diff_data[~np.isnan(diff_data)])           

        if all_diffs:
            if 'vmin' not in kwargs:
                kwargs['vmin'] = np.percentile(all_diffs, 2)
            if 'vmax' not in kwargs:
                kwargs['vmax'] = np.percentile(all_diffs, 98)
    
    # Create normalization based on norm_type
    if norm_type == 'custom' and custom_levels is not None:
        # Use custom discrete levels
        norm = BoundaryNorm(custom_levels, ncolors=256, clip=True)
    elif norm_type == 'log':
        # For log scale, all values must be positive
        norm = LogNorm(vmin=kwargs.get('vmin', 0.1), vmax=kwargs.get('vmax', 10))
    elif norm_type == 'symlog':
        # Symmetric log scale - good for data with both positive and negative values
        # linthresh defines the range [-linthresh, linthresh] where scale is linear
        norm = SymLogNorm(linthresh=linthresh, 
                         vmin=kwargs.get('vmin', -20), 
                         vmax=kwargs.get('vmax', 20),
                         base=10)
    else:  # 'linear'
        norm = Normalize(vmin=kwargs.get('vmin'), vmax=kwargs.get('vmax'))
    
    # Remove vmin/vmax from kwargs since we're using norm
    plot_kwargs = {k: v for k, v in kwargs.items() if k not in ['vmin', 'vmax']}
    plot_kwargs['norm'] = norm
    
    images = []
    for i, (dataset, name) in enumerate(zip(model_datasets, model_names)):
        if i < len(axes):
            title = f"{name} - {ref_name}"
            imsh = plot_map_diff_single(
                dataset, ref_dataset, 
                axes[i], extent=extent, title=title, add_lat_lines=add_lat_lines, **plot_kwargs
            )
            images.append(imsh)
    
    # Add model spread subplot in the last empty position
    if show_spread and len(model_datasets) < len(axes):
        spread_idx = len(model_datasets)
        
        try:
            # Stack all model data on the original HEALPix grid
            model_stack = np.stack([ds.values for ds in model_datasets], axis=0)
            std_dev_healpix = np.std(model_stack, axis=0, ddof=1)
            
            # Create an xarray DataArray with the same structure as the original datasets
            std_dev_da = model_datasets[0].copy()
            std_dev_da.values = std_dev_healpix
            
            # Plot the standard deviation map
            ax_spread = axes[spread_idx]
            if extent is not None:
                ax_spread.set_extent(extent, crs=ccrs.PlateCarree())
            else:
                ax_spread.set_global()
            
            std_map = helper.get_nn_data(std_dev_da, ax=ax_spread)
            
            # Use a different colormap for spread (no diverging colormap needed)
            spread_cmap = kwargs.get('cmap', 'viridis')
            if 'cmap' in kwargs:
                spread_cmap = 'YlOrRd'  # Sequential colormap for spread
            
            # Create normalization for spread (always positive, can use log)
            if norm_type == 'log':
                spread_norm = LogNorm(vmin=0.1, vmax=vmax_spread if vmax_spread else np.nanmax(std_map))
            else:
                spread_norm = Normalize(vmin=0, vmax=vmax_spread if vmax_spread else None)
            
            imsh_spread = ax_spread.imshow(
                std_map, 
                extent=ax_spread.get_xlim() + ax_spread.get_ylim(), 
                origin="lower",
                cmap=spread_cmap,
                norm=spread_norm
            )
            
            ax_spread.add_feature(cf.COASTLINE, linewidth=0.8)
            
            if add_lat_lines:
                lons_line = np.linspace(-180, 180, 100)
                ax_spread.plot(lons_line, np.full_like(lons_line, 30), 
                       transform=ccrs.PlateCarree(), 
                       color='gray', linewidth=1, alpha=0.7, linestyle='--')
                ax_spread.plot(lons_line, np.full_like(lons_line, -30), 
                       transform=ccrs.PlateCarree(), 
                       color='gray', linewidth=1, alpha=0.7, linestyle='--')
            
            # Draw region boxes if requested
            if draw_regions is not None:
                from matplotlib.patches import Rectangle
                
                region_colors = {
                    "W Pacific": 'k',
                    "E Pacific": 'k',
                    "Indian": 'k',
                    "Atlantic": 'k'
                }
                
                for region_name, bounds in draw_regions.items():
                    lon_min, lon_max, lat_min, lat_max = bounds
                    color = region_colors.get(region_name, 'white')
                    width = lon_max - lon_min
                    height = lat_max - lat_min
                    
                    rect = Rectangle(
                        (lon_min, lat_min), width, height,
                        linewidth=2, edgecolor=color, facecolor='none',
                        transform=ccrs.PlateCarree(), zorder=10
                    )
                    ax_spread.add_patch(rect)
            
            ax_spread.set_title("Model Spread (Std Dev)", fontsize=10)
            
            # Add separate colorbar for spread
            cbar_spread = fig.colorbar(imsh_spread, ax=ax_spread, orientation='horizontal', 
                                      shrink=0.6, pad=0.05, aspect=15)
            cbar_spread.set_label(colorbar_label, fontsize=8)
            cbar_spread.ax.tick_params(labelsize=7)
            
        except Exception as e:
            print(f"Warning: Could not calculate model spread: {e}")
            axes[spread_idx].set_visible(False)
    
    # Hide remaining unused subplots
    start_hide = len(model_datasets) + (1 if show_spread else 0)
    for i in range(start_hide, len(axes)):
        axes[i].set_visible(False)
    
    # Add colorbar for difference maps
    cbar = fig.colorbar(images[0], ax=axes[:len(model_datasets)], shrink=0.8, pad=0.02)
    cbar.set_label(colorbar_label)
    
    if suptitle:
        fig.suptitle(suptitle, fontsize=14, y=0.95)
    
    return fig, axes, images


def plot_std_map(model_datasets, custom_levels = np.arange(0,6,1), colorbar_label="", extent=None, 
                 mcs_datasets=None, mcs_std_threshold=None, mcs_contour_color='k', 
                 mcs_contour_linewidth=1, mcs_contour_smooth_sigma=2, **kwargs):
    """
    Plot standard deviation map with optional MCS contour overlay.
    
    Parameters:
    -----------
    model_datasets : list
        List of datasets for the main shaded plot
    custom_levels : array-like
        Contour levels for the shaded plot
    colorbar_label : str
        Label for the colorbar
    extent : tuple or None
        Map extent [lon_min, lon_max, lat_min, lat_max]
    mcs_datasets : list or None
        Optional list of MCS datasets for contour overlay
    mcs_std_threshold : float or None
        Standard deviation threshold value for MCS contour
    mcs_contour_color : str
        Color of the MCS contour line (default: 'k')
    mcs_contour_linewidth : float
        Width of the MCS contour line (default: 1)
    mcs_contour_smooth_sigma : float
        Gaussian smoothing sigma for MCS contour (default: 2)
    **kwargs : dict
        Additional keyword arguments (e.g., cmap)
    """
    
    
    projection = ccrs.Robinson(central_longitude=-135.5808361)
    fig, ax = plt.subplots(1,1, figsize=(6,6), subplot_kw={"projection": projection})
    
    # Stack all model data on the original HEALPix grid
    model_stack = np.stack([ds.values for ds in model_datasets], axis=0)
    std_dev_healpix = np.std(model_stack, axis=0, ddof=1)
    
    # Create an xarray DataArray with the same structure as the original datasets
    std_dev_da = model_datasets[0].copy()
    std_dev_da.values = std_dev_healpix
    
    # Plot the standard deviation map
    ax_spread = ax
    if extent is not None:
        ax_spread.set_extent(extent, crs=ccrs.PlateCarree())
    else:
        ax_spread.set_global()
    
    std_map = helper.get_nn_data(std_dev_da, ax=ax_spread)
    
    # Use a different colormap for spread (no diverging colormap needed)
    spread_cmap = kwargs.get('cmap', 'viridis')
    if 'cmap' in kwargs:
        spread_cmap = kwargs.get('cmap')  # Sequential colormap for spread
    
    # Create normalization for spread (always positive, can use log)
    spread_norm = norm = BoundaryNorm(custom_levels, ncolors=256, clip=True) 
    
    imsh_spread = ax_spread.imshow(
        std_map, 
        extent=ax_spread.get_xlim() + ax_spread.get_ylim(), 
        origin="lower",
        cmap=spread_cmap,
        norm=spread_norm
    )
    
    # Add MCS contour if datasets and threshold are provided
    if mcs_datasets is not None and mcs_std_threshold is not None:
        # Calculate standard deviation for MCS datasets
        mcs_stack = np.stack([ds.values for ds in mcs_datasets], axis=0)
        mcs_std_healpix = np.std(mcs_stack, axis=0, ddof=1)
        
        # Create DataArray for MCS std
        mcs_std_da = mcs_datasets[0].copy()
        mcs_std_da.values = mcs_std_healpix
        
        # Convert to map grid using the same helper function
        mcs_std_map = helper.get_nn_data(mcs_std_da, ax=ax_spread)
        
        # Apply Gaussian smoothing
        mcs_std_map_smooth = gaussian_filter(mcs_std_map, sigma=mcs_contour_smooth_sigma)
        
        # Create contour
        # Get the extent for the contour plot
        extent_vals = ax_spread.get_xlim() + ax_spread.get_ylim()
        x = np.linspace(extent_vals[0], extent_vals[1], mcs_std_map_smooth.shape[1])
        y = np.linspace(extent_vals[2], extent_vals[3], mcs_std_map_smooth.shape[0])
        
        ax_spread.contour(x, y, mcs_std_map_smooth, levels=[mcs_std_threshold], 
                         colors=mcs_contour_color, linewidths=mcs_contour_linewidth,
                         transform=ax_spread.transData)
    
    ax_spread.add_feature(cf.COASTLINE, linewidth=0.8)
    # Add separate colorbar for spread
    cbar_spread = fig.colorbar(imsh_spread, ax=ax_spread, orientation='horizontal', 
                              shrink=0.6, pad=0.05, aspect=15)
    cbar_spread.set_label(colorbar_label, fontsize=8)
    cbar_spread.ax.tick_params(labelsize=7)
    
    return fig, ax


    