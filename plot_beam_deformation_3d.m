%% ========================================================================
%  plot_beam_deformation_3d.m
%  --------------------------------------------------------------------------
%  3D visualisation of beam / column deformation with double-plane
%  projections, Origin-style (publication-ready) formatting.
%
%  Data columns expected (Excel / CSV / TXT / DAT):
%     L  -  length coordinate along the member axis                 [m]
%     H  -  horizontal displacement (lateral deflection)            [mm]
%     V  -  vertical displacement                                   [mm]
%
%  Accepted layouts (auto-detected):
%     3 columns  ->  [L, H, V]
%     >=4 cols   ->  [ID, L, H, V, ...] (first col = point id, ignored)
%
%  Usage:
%     Just run the script. A file picker will pop up; select your data file.
%     Adjust user parameters in Section 1 as needed (e.g. scale factor).
%
%  Outputs:
%     beam_deformation_3d.png  (600 DPI raster)
%     beam_deformation_3d.pdf  (vector version)
%     beam_deformation_panels.png / .pdf  (2x2 multi-view companion figure)
%
%  No additional toolbox required.
%% ========================================================================

clear;  clc;  close all;

%% -------------------- 1. User-adjustable parameters ---------------------
scale        = 50;                 % displacement amplification factor
fontName     = 'Times New Roman';  % Origin default serif face
fontSize     = 12;
axLineWidth  = 1.2;
curveLW      = 1.8;
projLW       = 1.4;
refLW        = 1.2;
markerSize   = 6;
exportDPI    = 600;

% Origin-style classic palette
cRef   = [0.50 0.50 0.50];   % reference (undeformed) - grey
cDef   = [0.85 0.11 0.14];   % deformed curve        - deep red
cHproj = [0.12 0.47 0.71];   % horizontal projection - blue
cVproj = [0.17 0.63 0.17];   % vertical projection   - green
cAux   = [0.70 0.70 0.70];   % auxiliary guides      - light grey

%% ----------------------- 2. Select and load data ------------------------
[fname, fpath] = uigetfile( ...
    {'*.xlsx;*.xls;*.csv;*.txt;*.dat', ...
      'Data files (*.xlsx, *.xls, *.csv, *.txt, *.dat)'; ...
     '*.*', 'All files (*.*)'}, ...
    'Select beam / column deformation data');
if isequal(fname, 0)
    error('No file selected. Aborted.');
end
fullName = fullfile(fpath, fname);
fprintf('Loading data: %s\n', fullName);

raw = readmatrix(fullName);
raw = raw(all(~isnan(raw), 2), :);         % drop NaN rows

nCol = size(raw, 2);
switch true
    case nCol == 3
        L = raw(:, 1);  H = raw(:, 2);  V = raw(:, 3);
    case nCol >= 4
        L = raw(:, 2);  H = raw(:, 3);  V = raw(:, 4);
    otherwise
        error('Data must have at least 3 numeric columns (L, H, V).');
end

[L, idx] = sort(L, 'ascend');
H = H(idx);
V = V(idx);

fprintf('Loaded %d points.  L: [%.3f, %.3f] m,  H: [%.3f, %.3f] mm,  V: [%.3f, %.3f] mm\n', ...
    numel(L), min(L), max(L), min(H), max(H), min(V), max(V));

%% --------------------- 3. Coordinate construction -----------------------
% Axis mapping:  X <- H (horizontal disp.),  Y <- L (length),  Z <- V (vertical disp.)
X  = H * scale;    % mm (amplified for visualisation)
Y  = L;            % m
Z  = V * scale;    % mm (amplified)

X0 = zeros(size(L));   % undeformed reference
Z0 = zeros(size(L));

% Axis limits with a small padding
pad = @(v, p) [min(v) - p*range(v), max(v) + p*range(v)];
rX  = range(X);  if rX == 0, rX = 1; end
rY  = range(Y);  if rY == 0, rY = 1; end
rZ  = range(Z);  if rZ == 0, rZ = 1; end
xlim_ = [min([X;0]) - 0.10*rX, max([X;0]) + 0.10*rX];
ylim_ = [min(Y) - 0.02*rY,     max(Y) + 0.02*rY];
zlim_ = [min([Z;0]) - 0.10*rZ, max([Z;0]) + 0.10*rZ];

% Projection-plane locations
Zwall = zlim_(1);   % H-L projection on the bottom-back wall
Xwall = xlim_(2);   % V-L projection on the right side wall

%% ====================== 4. MAIN FIGURE : 3D view ========================
fig1 = figure('Color', 'w', 'Units', 'centimeters', ...
              'Position', [2 2 22 16], 'Name', '3D Beam Deformation');
ax = axes('Parent', fig1);  hold(ax, 'on');

% -- auxiliary guide lines from deformed point to its two projections
for k = 1:numel(L)
    plot3(ax, [X(k) X(k)], [Y(k) Y(k)], [Z(k) Zwall], ...
        '-', 'Color', cAux, 'LineWidth', 0.5);
    plot3(ax, [X(k) Xwall], [Y(k) Y(k)], [Z(k) Z(k)], ...
        '-', 'Color', cAux, 'LineWidth', 0.5);
end

% -- undeformed reference (straight axis along Y, at X=0, Z=0)
hRef = plot3(ax, X0, Y, Z0, '--', 'Color', cRef, ...
    'LineWidth', refLW, 'Marker', 'o', 'MarkerSize', markerSize-1, ...
    'MarkerFaceColor', 'w', 'MarkerEdgeColor', cRef);

% -- deformed 3D curve
hDef = plot3(ax, X, Y, Z, '-', 'Color', cDef, ...
    'LineWidth', curveLW, 'Marker', 'o', 'MarkerSize', markerSize, ...
    'MarkerFaceColor', cDef, 'MarkerEdgeColor', 'k');

% -- H-L projection (horizontal displacement) on Z = Zwall wall
hHP = plot3(ax, X, Y, Zwall*ones(size(Y)), '-', 'Color', cHproj, ...
    'LineWidth', projLW, 'Marker', 's', 'MarkerSize', markerSize-1, ...
    'MarkerFaceColor', cHproj, 'MarkerEdgeColor', 'k');

% -- V-L projection (vertical displacement) on X = Xwall wall
hVP = plot3(ax, Xwall*ones(size(Y)), Y, Z, '-', 'Color', cVproj, ...
    'LineWidth', projLW, 'Marker', '^', 'MarkerSize', markerSize-1, ...
    'MarkerFaceColor', cVproj, 'MarkerEdgeColor', 'k');

% -- axis cosmetics
xlabel(ax, 'Horizontal displacement \itH\rm (mm)', ...
    'FontName', fontName, 'FontSize', fontSize+1);
ylabel(ax, 'Length \itL\rm (m)', ...
    'FontName', fontName, 'FontSize', fontSize+1);
zlabel(ax, 'Vertical displacement \itV\rm (mm)', ...
    'FontName', fontName, 'FontSize', fontSize+1);

title(ax, sprintf('3D beam deformation  (displacement scale = \\times%g)', scale), ...
    'FontName', fontName, 'FontSize', fontSize+2, 'FontWeight', 'bold', ...
    'Interpreter', 'tex');

xlim(ax, xlim_);  ylim(ax, ylim_);  zlim(ax, zlim_);
view(ax, 135, 25);
grid(ax, 'on');  box(ax, 'on');

set(ax, 'FontName', fontName, 'FontSize', fontSize, ...
    'LineWidth', axLineWidth, 'TickDir', 'in', ...
    'TickLength', [0.015 0.025], 'Layer', 'top', 'Color', 'w', ...
    'XColor', 'k', 'YColor', 'k', 'ZColor', 'k', ...
    'XMinorTick', 'on', 'YMinorTick', 'on', 'ZMinorTick', 'on', ...
    'GridLineStyle', ':',  'GridAlpha', 0.25, ...
    'MinorGridLineStyle', ':', 'MinorGridAlpha', 0.08, ...
    'BoxStyle', 'full');

lg = legend(ax, [hRef, hDef, hHP, hVP], ...
    {'Undeformed axis', 'Deformed curve (3D)', ...
     'H-L projection (horizontal)', 'V-L projection (vertical)'}, ...
    'Location', 'northeast', 'Box', 'on', ...
    'FontName', fontName, 'FontSize', fontSize-1, ...
    'EdgeColor', 'k', 'Color', 'w');
lg.ItemTokenSize = [18 10];

% annotate scale factor inside axes (top-left corner)
text(ax, xlim_(1), ylim_(2), zlim_(2), ...
    sprintf('  scale \\times %g', scale), ...
    'FontName', fontName, 'FontSize', fontSize-1, ...
    'VerticalAlignment', 'top', 'HorizontalAlignment', 'left', ...
    'BackgroundColor', [1 1 1 0.6], 'Margin', 2, ...
    'Interpreter', 'tex');

hold(ax, 'off');

%% ---------------------- 5. Export the main figure -----------------------
try
    exportgraphics(fig1, 'beam_deformation_3d.png', 'Resolution', exportDPI);
    exportgraphics(fig1, 'beam_deformation_3d.pdf', 'ContentType', 'vector');
    fprintf('Saved: beam_deformation_3d.png / .pdf\n');
catch ME
    warning('exportgraphics failed (%s). Falling back to print.', ME.message);
    print(fig1, 'beam_deformation_3d.png', '-dpng', sprintf('-r%d', exportDPI));
end

%% ================= 6. COMPANION FIGURE : 2x2 panel layout ================
fig2 = figure('Color', 'w', 'Units', 'centimeters', ...
              'Position', [3 3 26 20], 'Name', 'Deformation panels');
tl = tiledlayout(fig2, 2, 2, 'Padding', 'compact', 'TileSpacing', 'compact');

% --- (1,1) 3D deformed curve (simplified, no auxiliaries) ---
ax1 = nexttile(tl, 1);  hold(ax1, 'on');
plot3(ax1, X0, Y, Z0, '--', 'Color', cRef, 'LineWidth', refLW);
plot3(ax1, X, Y, Z, '-', 'Color', cDef, 'LineWidth', curveLW, ...
    'Marker', 'o', 'MarkerSize', markerSize-1, ...
    'MarkerFaceColor', cDef, 'MarkerEdgeColor', 'k');
plot3(ax1, X, Y, Zwall*ones(size(Y)), ':', 'Color', cHproj, 'LineWidth', projLW);
plot3(ax1, Xwall*ones(size(Y)), Y, Z, ':', 'Color', cVproj, 'LineWidth', projLW);
xlabel(ax1, '\itH\rm (mm)', 'FontName', fontName);
ylabel(ax1, '\itL\rm (m)',  'FontName', fontName);
zlabel(ax1, '\itV\rm (mm)', 'FontName', fontName);
title(ax1, '(a) 3D deformation', 'FontName', fontName, 'FontWeight', 'bold');
xlim(ax1, xlim_);  ylim(ax1, ylim_);  zlim(ax1, zlim_);
view(ax1, 135, 25);  grid(ax1, 'on');  box(ax1, 'on');
applyOriginStyle(ax1, fontName, fontSize, axLineWidth);
hold(ax1, 'off');

% --- (1,2) H vs L (horizontal deflection profile) ---
ax2 = nexttile(tl, 2);  hold(ax2, 'on');
plot(ax2, L, zeros(size(L)), '--', 'Color', cRef, 'LineWidth', refLW);
plot(ax2, L, H, '-', 'Color', cHproj, 'LineWidth', curveLW, ...
    'Marker', 's', 'MarkerSize', markerSize, ...
    'MarkerFaceColor', cHproj, 'MarkerEdgeColor', 'k');
xlabel(ax2, 'Length \itL\rm (m)',                'FontName', fontName);
ylabel(ax2, 'Horizontal displacement \itH\rm (mm)', 'FontName', fontName);
title(ax2, '(b) Horizontal deflection  H(L)', 'FontName', fontName, 'FontWeight', 'bold');
grid(ax2, 'on');  box(ax2, 'on');
applyOriginStyle(ax2, fontName, fontSize, axLineWidth);
hold(ax2, 'off');

% --- (2,1) V vs L (vertical deflection profile) ---
ax3 = nexttile(tl, 3);  hold(ax3, 'on');
plot(ax3, L, zeros(size(L)), '--', 'Color', cRef, 'LineWidth', refLW);
plot(ax3, L, V, '-', 'Color', cVproj, 'LineWidth', curveLW, ...
    'Marker', '^', 'MarkerSize', markerSize, ...
    'MarkerFaceColor', cVproj, 'MarkerEdgeColor', 'k');
xlabel(ax3, 'Length \itL\rm (m)',              'FontName', fontName);
ylabel(ax3, 'Vertical displacement \itV\rm (mm)', 'FontName', fontName);
title(ax3, '(c) Vertical deflection  V(L)', 'FontName', fontName, 'FontWeight', 'bold');
grid(ax3, 'on');  box(ax3, 'on');
applyOriginStyle(ax3, fontName, fontSize, axLineWidth);
hold(ax3, 'off');

% --- (2,2) H vs V (cross-section trajectory, colour-coded by L) ---
ax4 = nexttile(tl, 4);  hold(ax4, 'on');
% reference origin
plot(ax4, 0, 0, 'o', 'MarkerSize', markerSize+2, ...
    'MarkerFaceColor', 'w', 'MarkerEdgeColor', 'k', 'LineWidth', 1.0);
% coloured scatter along the curve
scatter(ax4, H, V, (markerSize+2)^2, L, 'filled', ...
    'MarkerEdgeColor', 'k', 'LineWidth', 0.6);
plot(ax4, H, V, '-', 'Color', cDef, 'LineWidth', curveLW);
cb = colorbar(ax4);
cb.Label.String     = 'Length \itL\rm (m)';
cb.Label.FontName   = fontName;
cb.Label.FontSize   = fontSize;
cb.Label.Interpreter= 'tex';
cb.LineWidth        = axLineWidth;
cb.TickDirection    = 'in';
colormap(ax4, turbo);
xlabel(ax4, 'Horizontal disp. \itH\rm (mm)', 'FontName', fontName);
ylabel(ax4, 'Vertical disp. \itV\rm (mm)',   'FontName', fontName);
title(ax4, '(d) Displacement trajectory  H-V', 'FontName', fontName, 'FontWeight', 'bold');
axis(ax4, 'equal');  grid(ax4, 'on');  box(ax4, 'on');
applyOriginStyle(ax4, fontName, fontSize, axLineWidth);
hold(ax4, 'off');

title(tl, sprintf('Beam / column deformation overview  (displacement scale in (a) = \\times%g)', scale), ...
    'FontName', fontName, 'FontSize', fontSize+2, 'FontWeight', 'bold', ...
    'Interpreter', 'tex');

try
    exportgraphics(fig2, 'beam_deformation_panels.png', 'Resolution', exportDPI);
    exportgraphics(fig2, 'beam_deformation_panels.pdf', 'ContentType', 'vector');
    fprintf('Saved: beam_deformation_panels.png / .pdf\n');
catch ME
    warning('exportgraphics failed (%s). Falling back to print.', ME.message);
    print(fig2, 'beam_deformation_panels.png', '-dpng', sprintf('-r%d', exportDPI));
end

fprintf('Done.\n');

%% ======================= Local helper functions =========================
function applyOriginStyle(ax, fontName, fontSize, axLineWidth)
% Apply the Origin-like publication style to an axes handle.
    set(ax, ...
        'FontName',           fontName, ...
        'FontSize',           fontSize, ...
        'LineWidth',          axLineWidth, ...
        'TickDir',            'in', ...
        'TickLength',         [0.015 0.025], ...
        'Layer',              'top', ...
        'Color',              'w', ...
        'XColor',             'k', ...
        'YColor',             'k', ...
        'ZColor',             'k', ...
        'XMinorTick',         'on', ...
        'YMinorTick',         'on', ...
        'ZMinorTick',         'on', ...
        'GridLineStyle',      ':', ...
        'GridAlpha',          0.25, ...
        'MinorGridLineStyle', ':', ...
        'MinorGridAlpha',     0.08);
end
