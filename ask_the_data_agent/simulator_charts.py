import plotly.graph_objects as go


def sensitivity_chart(x, y, x_label, y_label="Contribution (₹)", zero=True):
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines+markers",
                              line=dict(color="#4d58d9", width=3),
                              hovertemplate="%{x:,.2f}<br>₹%{y:,.2f}<extra></extra>"))
    if zero:
        fig.add_hline(y=0, line_dash="dash", line_color="#b45309")
    fig.update_layout(template="plotly_white", xaxis_title=x_label, yaxis_title=y_label,
                      margin=dict(l=30, r=20, t=20, b=35), hovermode="x")
    fig.update_yaxes(tickprefix="₹", tickformat=",.0f")
    return fig


def comparison_chart(frame):
    colors = ["#16836b" if v >= 0 else "#c2413b" for v in frame.contribution]
    fig = go.Figure(go.Bar(x=frame.scenario, y=frame.contribution, marker_color=colors,
                           hovertemplate="%{x}<br>₹%{y:,.2f}<extra></extra>"))
    fig.add_hline(y=0, line_dash="dash", line_color="#b45309")
    fig.update_layout(template="plotly_white", yaxis_title="Period contribution (₹)",
                      margin=dict(l=30, r=20, t=20, b=35))
    fig.update_yaxes(tickprefix="₹", tickformat=",.0f")
    return fig


def sensitivity_heatmap(x, y, values, x_label, y_label):
    fig = go.Figure(go.Heatmap(x=x, y=y, z=values, colorscale="RdYlGn", zmid=0,
                              colorbar=dict(title="₹ contribution"),
                              hovertemplate="%{x}<br>%{y}<br>₹%{z:,.2f}<extra></extra>"))
    fig.update_layout(template="plotly_white", xaxis_title=x_label, yaxis_title=y_label,
                      margin=dict(l=35, r=20, t=20, b=35))
    return fig
