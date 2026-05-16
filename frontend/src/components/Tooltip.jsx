import React, { useState } from 'react';

const Tooltip = ({ content, children, side = 'left' }) => {
    const [isVisible, setIsVisible] = useState(false);

    return (
        <div 
            className="relative flex items-center w-full justify-center"
            onMouseEnter={() => setIsVisible(true)}
            onMouseLeave={() => setIsVisible(false)}
        >
            {isVisible && (
                <div 
                    className={`absolute ${side === 'left' ? 'right-full mr-2' : 'left-full ml-2'} px-2 py-1 bg-gray-800 text-white text-xs rounded whitespace-nowrap z-50 pointer-events-none shadow-md`}
                    style={{ top: '50%', transform: 'translateY(-50%)' }}
                >
                    {content}
                    {/* Arrow */}
                    <div 
                        className={`absolute top-1/2 -translate-y-1/2 w-0 h-0 border-solid ${
                            side === 'left' 
                                ? 'right-[-4px] border-y-4 border-y-transparent border-l-4 border-l-gray-800' 
                                : 'left-[-4px] border-y-4 border-y-transparent border-r-4 border-r-gray-800'
                        }`}
                    ></div>
                </div>
            )}
            {children}
        </div>
    );
};

export default Tooltip;
